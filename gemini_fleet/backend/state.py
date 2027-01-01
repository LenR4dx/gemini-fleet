"""Persistent session/state management, multi-project ownership guards, and panel state push."""

from __future__ import annotations

import json
import re
import time
from typing import Any

from ..browser import ab_eval, broadcast_panel_sync
import hashlib
from ..surfaces import SURFACE_CONSUMER, SURFACE_ENTERPRISE, parse_fleet_url, prefer_state_key, state_key, worker_url
from ..config import (
    MAX_WORKERS_PER_ACCOUNT,
    PANEL_STORAGE_KEY,
    PANEL_SYNC_CHANNEL,
    ROSTER_FILE,
    SESSIONS_FILE,
    STATE_FILE,
    atomic_write_json,
    read_json,
    sanitize_project_name,
    state_lock,
)


def _copy_surface_fields(src: dict[str, Any], dest: dict[str, Any]) -> None:
    """Keep Enterprise routing fields on session rows. Consumer rows stay unchanged."""
    surface = str(src.get("surface") or "")
    if surface in (SURFACE_CONSUMER, SURFACE_ENTERPRISE):
        dest["surface"] = surface
    if src.get("agentId"):
        dest["agentId"] = str(src["agentId"])
    key = src.get("accountKey")
    if isinstance(key, str) and len(key) == 64 and all(c in "0123456789abcdef" for c in key):
        dest["accountKey"] = key


def load_state() -> dict[str, Any]:
    """Load persisted backend conversation telemetry and acknowledged turn map."""
    data = read_json(STATE_FILE, None)
    if isinstance(data, dict):
        return data
    return {"convs": {}, "acked": {}, "updatedTs": 0}


def save_state(st: dict[str, Any]) -> None:
    """Atomically persist backend conversation state (call inside ``state_lock()``)."""
    st["updatedTs"] = int(time.time())
    atomic_write_json(STATE_FILE, st, sort_keys=True)


MAX_HISTORY_ITEMS = 120
MAX_ARCHIVED_TURN_RESP_CHARS = 4000


def _norm_steps(raw_steps: Any) -> list[dict[str, Any]]:
    if not isinstance(raw_steps, list):
        return []
    out: list[dict[str, Any]] = []
    for i, st in enumerate(raw_steps):
        if isinstance(st, dict):
            title = str(st.get("title") or "").strip()
            if title:
                out.append({"idx": int(st.get("idx") or (i + 1)), "title": title})
        elif isinstance(st, str) and st.strip():
            out.append({"idx": i + 1, "title": st.strip()})
    return out


def make_turn_history_entry(rec: dict[str, Any], *, max_resp_chars: int = MAX_ARCHIVED_TURN_RESP_CHARS) -> dict[str, Any] | None:
    """Build a normalized ``type='turn'`` history snapshot from a conversation/scan dict."""
    if not isinstance(rec, dict):
        return None
    resp_id = rec.get("respId")
    steps = _norm_steps(rec.get("steps"))
    step_count = max(int(rec.get("stepCount") or 0), len(steps))
    last_step = str(rec.get("lastStep") or (steps[-1]["title"] if steps else ""))[:160]
    resp_full = str(rec.get("respFull") or "")
    resp_tail = str(rec.get("respTail") or (resp_full[-300:].replace("\n", " ").strip() if resp_full else ""))[:500]
    if not resp_id and not steps and not resp_tail and not last_step:
        return None
    ts = int(rec.get("firstSeenTs") or rec.get("tsSec") or rec.get("ts") or rec.get("lastChangeTs") or time.time())
    tid = f"turn:{resp_id}" if resp_id else f"turn:ts:{ts}"
    return {
        "id": tid,
        "type": "turn",
        "ts": ts,
        "updatedTs": int(rec.get("lastChangeTs") or rec.get("lastPollTs") or ts),
        "respId": str(resp_id) if resp_id else None,
        "kind": str(rec.get("kind") or "UNKNOWN"),
        "promptHead": str(rec.get("promptHead") or "")[:200],
        "stepCount": step_count,
        "lastStep": last_step,
        "steps": steps,
        "respTail": resp_tail,
        "respFull": resp_full[-max_resp_chars:] if resp_full else "",
        "zipNames": [str(z) for z in (rec.get("zipNames") or [])[:6]],
    }


def make_action_history_entry(
    action: str,
    summary: str,
    *,
    actor: str = "system",
    detail: str = "",
    ts: int | None = None,
    meta: dict[str, Any] | None = None,
    event_id: str | None = None,
) -> dict[str, Any]:
    """Build a normalized ``type='action'`` history event (resume, approve, janitor, manual action, etc.)."""
    now_i = int(time.time()) if ts is None else int(ts)
    act = str(action or "action").strip() or "action"
    act_actor = str(actor or "system").strip() or "system"
    summ = str(summary or act).strip()[:240]
    det = str(detail or "").strip()[:1200]
    if not event_id:
        digest = hashlib.sha1(f"{now_i // 5}|{act}|{act_actor}|{summ}|{det[:120]}".encode("utf-8")).hexdigest()[:10]
        event_id = f"act:{now_i}:{act}:{digest}"
    ev: dict[str, Any] = {
        "id": str(event_id),
        "type": "action",
        "ts": now_i,
        "action": act,
        "actor": act_actor,
        "summary": summ,
    }
    if det:
        ev["detail"] = det
    if isinstance(meta, dict) and meta:
        ev["meta"] = dict(meta)
    return ev


def merge_worker_history(
    existing: list[dict[str, Any]] | None,
    incoming: list[dict[str, Any]] | None,
    *,
    max_items: int = MAX_HISTORY_ITEMS,
) -> list[dict[str, Any]]:
    """Chronologically merge and deduplicate turn snapshots + action events without dropping prior history."""
    by_turn: dict[str, dict[str, Any]] = {}
    by_act_id: dict[str, dict[str, Any]] = {}
    act_fp_to_id: dict[tuple[int, str, str, str], str] = {}

    def ingest(raw_list: list[dict[str, Any]] | None) -> None:
        if not isinstance(raw_list, list):
            return
        for item in raw_list:
            if not isinstance(item, dict):
                continue
            itype = str(item.get("type") or "")
            if itype == "turn":
                rid = item.get("respId")
                key = f"turn:{rid}" if rid else str(item.get("id") or f"turn:ts:{int(item.get('ts') or 0)}")
                steps = _norm_steps(item.get("steps"))
                cur = by_turn.get(key)
                if cur is None:
                    by_turn[key] = {
                        "id": key,
                        "type": "turn",
                        "ts": int(item.get("ts") or 0),
                        "updatedTs": int(item.get("updatedTs") or item.get("ts") or 0),
                        "respId": str(rid) if rid else None,
                        "kind": str(item.get("kind") or "UNKNOWN"),
                        "promptHead": str(item.get("promptHead") or "")[:200],
                        "stepCount": max(int(item.get("stepCount") or 0), len(steps)),
                        "lastStep": str(item.get("lastStep") or (steps[-1]["title"] if steps else ""))[:160],
                        "steps": steps,
                        "respTail": str(item.get("respTail") or "")[:500],
                        "respFull": str(item.get("respFull") or "")[-MAX_ARCHIVED_TURN_RESP_CHARS:],
                        "zipNames": [str(z) for z in (item.get("zipNames") or [])[:6]],
                    }
                else:
                    # Preserve earliest non-zero turn start timestamp, richest step list, and latest state
                    inc_ts = int(item.get("ts") or 0)
                    if inc_ts > 0 and (cur["ts"] <= 0 or inc_ts < cur["ts"]):
                        cur["ts"] = inc_ts
                    inc_upd = int(item.get("updatedTs") or inc_ts)
                    if inc_upd >= cur["updatedTs"]:
                        cur["updatedTs"] = inc_upd
                        if item.get("kind") and item.get("kind") != "UNKNOWN":
                            cur["kind"] = str(item["kind"])
                    if item.get("promptHead") and not cur.get("promptHead"):
                        cur["promptHead"] = str(item["promptHead"])[:200]
                    if len(steps) >= len(cur["steps"]) and steps:
                        cur["steps"] = steps
                    cur["stepCount"] = max(int(cur.get("stepCount") or 0), int(item.get("stepCount") or 0), len(cur["steps"]))
                    if item.get("lastStep") and (inc_upd >= cur["updatedTs"] or not cur.get("lastStep")):
                        cur["lastStep"] = str(item["lastStep"])[:160]
                    inc_full = str(item.get("respFull") or "")
                    if len(inc_full) >= len(cur.get("respFull") or "") and inc_full:
                        cur["respFull"] = inc_full[-MAX_ARCHIVED_TURN_RESP_CHARS:]
                    inc_tail = str(item.get("respTail") or "")
                    if inc_tail and (len(inc_tail) >= len(cur.get("respTail") or "") or inc_upd >= cur["updatedTs"]):
                        cur["respTail"] = inc_tail[:500]
                    if item.get("zipNames"):
                        merged_z = list(dict.fromkeys(list(cur.get("zipNames") or []) + [str(z) for z in item["zipNames"]]))
                        cur["zipNames"] = merged_z[:6]
            elif itype == "action":
                ts_i = int(item.get("ts") or 0)
                act = str(item.get("action") or "action")
                actor = str(item.get("actor") or "system")
                summ = str(item.get("summary") or act)[:240]
                eid = str(item.get("id") or f"act:{ts_i}:{act}:{hashlib.sha1(summ.encode('utf-8')).hexdigest()[:8]}")
                fp = (ts_i // 5, act, actor, summ)
                if eid in by_act_id:
                    continue
                if fp in act_fp_to_id:
                    prev_ev = by_act_id[act_fp_to_id[fp]]
                    if item.get("detail") and not prev_ev.get("detail"):
                        prev_ev["detail"] = str(item["detail"])[:1200]
                    continue
                ev: dict[str, Any] = {
                    "id": eid,
                    "type": "action",
                    "ts": ts_i,
                    "action": act,
                    "actor": actor,
                    "summary": summ,
                }
                if item.get("detail"):
                    ev["detail"] = str(item["detail"])[:1200]
                if isinstance(item.get("meta"), dict) and item["meta"]:
                    ev["meta"] = dict(item["meta"])
                by_act_id[eid] = ev
                act_fp_to_id[fp] = eid

    ingest(existing)
    ingest(incoming)

    combined = list(by_turn.values()) + list(by_act_id.values())
    combined.sort(key=lambda e: (int(e.get("ts") or 0), 0 if e.get("type") == "turn" else 1, str(e.get("id") or "")))
    if len(combined) > max_items:
        combined = combined[-max_items:]
    return combined


def archive_turn_into_history(prev: dict[str, Any] | None) -> list[dict[str, Any]]:
    """Return ``prev['history']`` with ``prev``'s active turn archived so switching ``respId`` never loses history."""
    if not isinstance(prev, dict):
        return []
    snap = make_turn_history_entry(prev)
    return merge_worker_history(prev.get("history"), [snap] if snap else [])


def record_conv_action(
    acct: int,
    conv_id: str,
    action: str,
    summary: str,
    *,
    actor: str = "system",
    detail: str = "",
    name: str = "",
    project: str | None = None,
    meta: dict[str, Any] | None = None,
    broadcast: bool = True,
) -> dict[str, Any]:
    """Persist an action event into a conversation's Inspect history and optionally broadcast to the live panel."""
    cid = str(conv_id).replace("c_", "", 1)
    ev = make_action_history_entry(action, summary, actor=actor, detail=detail, meta=meta)
    with state_lock():
        st = load_state()
        convs = st.setdefault("convs", {})
        key = prefer_state_key(convs, int(acct), cid)
        cur = convs.get(key) or {
            "name": name or f"u{int(acct)}_{cid[:6]}",
            "acct": int(acct),
            "convId": cid,
            "project": sanitize_project_name(project),
            "kind": "UNKNOWN",
        }
        if name and not cur.get("name"):
            cur["name"] = name
        if project and not cur.get("project"):
            cur["project"] = sanitize_project_name(project)
        cur["history"] = merge_worker_history(archive_turn_into_history(cur), [ev])
        convs[key] = cur
        save_state(st)
    if broadcast:
        broadcast_panel_sync({
            "type": "WORKER_ACTION",
            "acct": int(acct),
            "convId": cid,
            "name": cur.get("name") or name,
            "event": ev,
        })
    return ev


def slot_has_active_lease(entry: dict[str, Any], *, now: float | None = None) -> bool:
    """Return True if a ``convId=None`` slot currently holds an unexpired launch lease."""
    if entry.get("convId"):
        return False
    if entry.get("pendingOperation"):
        return True
    ts = float(entry.get("reservedUntilTs") or 0.0)
    cur = time.time() if now is None else float(now)
    return ts > cur


def load_sessions_raw() -> list[dict[str, Any]]:
    """Read raw worker slot records from ``SESSIONS_FILE`` (preserving free slots and active leases)."""
    data = read_json(SESSIONS_FILE, None)
    if not isinstance(data, dict):
        return []
    now = time.time()
    out: list[dict[str, Any]] = []
    for entry in data.get("sessions", []):
        if not isinstance(entry, dict) or "acct" not in entry:
            continue
        acct = int(entry["acct"])
        raw_cid = entry.get("convId")
        cid = str(raw_cid).replace("c_", "", 1) if raw_cid else None
        name = str(entry.get("name") or (f"u{acct}_{cid[:6]}" if cid else f"u{acct}_slot"))
        proj = sanitize_project_name(entry.get("project")) if cid else None
        rec: dict[str, Any] = {"name": name, "acct": acct, "convId": cid, "project": proj}
        _copy_surface_fields(entry, rec)
        if not cid and entry.get("pendingOperation"):
            rec["pendingOperation"] = str(entry["pendingOperation"])
        if cid and entry.get("ephemeralWipe"):
            rec["ephemeralWipe"] = True
        elif not cid:
            until = float(entry.get("reservedUntilTs") or 0.0)
            if until > now:
                rec["reservedUntilTs"] = until
                rproj = sanitize_project_name(entry.get("reservedProject"))
                if rproj:
                    rec["reservedProject"] = rproj
                if entry.get("leaseToken"):
                    rec["leaseToken"] = str(entry["leaseToken"])
        out.append(rec)
    return out


def save_sessions_raw(entries: list[dict[str, Any]]) -> None:
    """Atomically write worker slot records to ``SESSIONS_FILE`` (call inside ``state_lock()``)."""
    now = time.time()
    cleaned: list[dict[str, Any]] = []
    seen_names: set[tuple[int, str]] = set()
    for e in sorted(entries, key=lambda x: (int(x["acct"]), str(x["name"]))):
        acct = int(e["acct"])
        cid = str(e["convId"]).replace("c_", "", 1) if e.get("convId") else None
        name = str(e.get("name") or (f"u{acct}_{cid[:6]}" if cid else f"u{acct}_slot"))
        if (acct, name) in seen_names:
            continue
        seen_names.add((acct, name))
        proj = sanitize_project_name(e.get("project")) if cid else None
        rec: dict[str, Any] = {"name": name, "acct": acct, "convId": cid, "project": proj}
        _copy_surface_fields(e, rec)
        if not cid and e.get("pendingOperation"):
            rec["pendingOperation"] = str(e["pendingOperation"])
        if cid and e.get("ephemeralWipe"):
            rec["ephemeralWipe"] = True
        elif not cid:
            until = float(e.get("reservedUntilTs") or 0.0)
            if until > now:
                rec["reservedUntilTs"] = until
                rproj = sanitize_project_name(e.get("reservedProject"))
                if rproj:
                    rec["reservedProject"] = rproj
                if e.get("leaseToken"):
                    rec["leaseToken"] = str(e["leaseToken"])
        cleaned.append(rec)
    atomic_write_json(SESSIONS_FILE, {"sessions": cleaned})


def compact_account_slots(
    entries: list[dict[str, Any]],
    *,
    accts: set[int] | None = None,
    max_per_acct: int = MAX_WORKERS_PER_ACCOUNT,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Trim excess unleased FREE slots to ``<= max_per_acct`` and canonicalize legacy task-named FREE slots.

    Active sessions (``convId != None``) and unexpired launch leases are NEVER modified or dropped.
    Returns ``(compacted_entries, summary)`` where ``summary`` includes ``dropped``, ``renamed``, and
    per-account final slot counts.
    """
    now = time.time()
    by_acct: dict[int, list[dict[str, Any]]] = {}
    for e in entries:
        by_acct.setdefault(int(e["acct"]), []).append(dict(e))

    out: list[dict[str, Any]] = []
    dropped = 0
    renamed: dict[tuple[int, str], str] = {}
    dropped_names: set[tuple[int, str]] = set()
    canon_re = re.compile(r"^u(\d+)_(\d+)$")

    for acct in sorted(by_acct):
        rows = by_acct[acct]
        if accts is not None and acct not in accts:
            out.extend(rows)
            continue
        keep_busy: list[dict[str, Any]] = []
        free_unleased: list[dict[str, Any]] = []
        for r in rows:
            if r.get("convId") or slot_has_active_lease(r, now=now):
                keep_busy.append(r)
            else:
                free_unleased.append(r)

        used_names = {str(r["name"]) for r in keep_busy}
        allowed_free = max(0, int(max_per_acct) - len(keep_busy))

        # Prefer keeping already-canonical `u<acct>_<n>` free slots before legacy task-named ones
        def _free_sort_key(r: dict[str, Any]) -> tuple[int, int, str]:
            nm = str(r.get("name") or "")
            m = canon_re.match(nm)
            if m and int(m.group(1)) == acct:
                return (0, int(m.group(2)), nm)
            return (1, 0, nm)

        free_unleased.sort(key=_free_sort_key)
        kept_free = free_unleased[:allowed_free]
        for dr in free_unleased[allowed_free:]:
            dropped += 1
            dropped_names.add((acct, str(dr.get("name") or "")))

        # Canonicalize any remaining non-canonical legacy task-named FREE slots to `u<acct>_<k>`
        next_idx = 1
        final_free: list[dict[str, Any]] = []
        for r in kept_free:
            old_name = str(r.get("name") or "")
            m = canon_re.match(old_name)
            if m and int(m.group(1)) == acct and old_name not in used_names:
                used_names.add(old_name)
                final_free.append({"name": old_name, "acct": acct, "convId": None, "project": None})
            else:
                while f"u{acct}_{next_idx}" in used_names:
                    next_idx += 1
                new_name = f"u{acct}_{next_idx}"
                next_idx += 1
                used_names.add(new_name)
                if old_name != new_name:
                    renamed[(acct, old_name)] = new_name
                final_free.append({"name": new_name, "acct": acct, "convId": None, "project": None})

        out.extend(keep_busy)
        out.extend(final_free)

    return out, {
        "dropped": dropped,
        "renamed": {f"{a}:{old}": new for (a, old), new in renamed.items()},
        "droppedNames": sorted(f"{a}:{nm}" for a, nm in dropped_names),
        "totalSlots": len(out),
    }


def prune_orphan_state(st: dict[str, Any], live_entries: list[dict[str, Any]]) -> dict[str, int]:
    """Remove orphaned conversation/ack/retry entries from ``STATE_FILE`` no longer in ``SESSIONS_FILE``."""
    live_keys = {
        state_key(int(e["acct"]), str(e["convId"]), str(e.get("surface") or SURFACE_CONSUMER))
        for e in live_entries
        if e.get("convId")
    }
    pruned = {"convs": 0, "acked": 0, "other": 0}
    for bucket, counter_key in (("convs", "convs"), ("acked", "acked")):
        d = st.get(bucket)
        if isinstance(d, dict):
            stale = [k for k in list(d.keys()) if k not in live_keys]
            for k in stale:
                d.pop(k, None)
                pruned[counter_key] += 1
    for bucket in ("retry", "retry_state", "workers"):
        d = st.get(bucket)
        if isinstance(d, dict):
            stale = [k for k in list(d.keys()) if k not in live_keys]
            for k in stale:
                d.pop(k, None)
                pruned["other"] += 1
    return pruned


def load_tracked_conversations(
    project: str | None = None,
    include_free: bool = False,
) -> list[dict[str, Any]]:
    """Load worker slots from ``SESSIONS_FILE`` merged with any legacy ``ROSTER_FILE`` entries."""
    want_proj = sanitize_project_name(project)
    by_name: dict[tuple[int, str], dict[str, Any]] = {}
    seen_cids: set[tuple[int, str]] = set()

    for entry in load_sessions_raw():
        acct = int(entry["acct"])
        name = str(entry["name"])
        cid = entry.get("convId")
        proj = entry.get("project")
        surface = str(entry.get("surface") or SURFACE_CONSUMER)
        row: dict[str, Any] = {
            "name": name,
            "acct": acct,
            "convId": cid,
            "project": proj,
            "url": worker_url(surface, acct, cid) if cid else None,
            "source": "headless",
            "surface": surface,
        }
        if entry.get("agentId"):
            row["agentId"] = str(entry["agentId"])
        if entry.get("accountKey"):
            row["accountKey"] = str(entry["accountKey"])
        by_name[(acct, name)] = row
        if cid:
            seen_cids.add((acct, cid))

    roster = read_json(ROSTER_FILE, None)
    if isinstance(roster, dict):
        for entry in roster.get("tabs", []):
            url = str(entry.get("url") or "")
            m = re.match(r"^https://gemini\.google\.com/u/(\d+)/app/([0-9a-f]+)", url)
            if m:
                acct, cid = int(m.group(1)), m.group(2)
                name = str(entry.get("name") or f"u{acct}_{cid[:6]}")
                if (acct, cid) not in seen_cids and (acct, name) not in by_name:
                    by_name[(acct, name)] = {
                        "name": name,
                        "acct": acct,
                        "convId": cid,
                        "project": sanitize_project_name(entry.get("project")),
                        "url": f"https://gemini.google.com/u/{acct}/app/{cid}",
                        "source": "tab",
                    }
                    seen_cids.add((acct, cid))

    items: list[dict[str, Any]] = []
    for it in by_name.values():
        if not it.get("convId"):
            if include_free:
                items.append(it)
            continue
        if want_proj is not None and it.get("project") != want_proj:
            continue
        items.append(it)
    items.sort(key=lambda x: (x["acct"], x["name"]))
    return items


def list_free_slots(acct: int | None = None, include_unnamed_idle: bool = True) -> list[dict[str, Any]]:
    """Return ONLY unnamed, unleased worker slots eligible to be claimed by any coordinator instance."""
    convs = load_state().get("convs", {})
    now = time.time()
    out: list[dict[str, Any]] = []
    for entry in load_sessions_raw():
        if acct is not None and int(entry["acct"]) != int(acct):
            continue
        if entry.get("project") or slot_has_active_lease(entry, now=now):
            continue
        cid = entry.get("convId")
        if not cid:
            out.append({**entry, "freeReason": "no_active_session"})
        elif include_unnamed_idle:
            c = convs.get(prefer_state_key(convs, int(entry["acct"]), str(cid)), {})
            if c.get("kind") in (None, "", "DONE_ACKED", "DONE_WAIT", "IDLE", "FREE", "UNKNOWN"):
                out.append({**entry, "freeReason": f"unnamed_{c.get('kind') or 'idle'}"})
    out.sort(key=lambda x: (int(x["acct"]), str(x["name"])))
    return out


def assert_project_ownership(
    tgt: dict[str, Any],
    project: str | None,
    *,
    allow_claim_unnamed: bool = False,
    force: bool = False,
) -> None:
    """Fail closed if a command for ``project`` attempts to touch another project's worker."""
    if force or not project:
        return
    want = sanitize_project_name(project)
    owner = sanitize_project_name(tgt.get("project"))
    if owner and owner != want:
        raise RuntimeError(
            f"PROJECT_OWNERSHIP_CONFLICT: worker {tgt.get('name')} belongs to project '{owner}', "
            f"refused for project '{want}'."
        )
    if not owner and not allow_claim_unnamed:
        raise RuntimeError(
            f"PROJECT_OWNERSHIP_UNCLAIMED: worker {tgt.get('name')} is unnamed; claim it first for '{want}'."
        )


def resolve_target(spec: str, *, include_free: bool = True) -> dict[str, Any]:
    """Resolve a worker name, conversation ID, URL, or ``<acct>:<convId>`` specifier."""
    for it in load_tracked_conversations(include_free=include_free):
        cid = it.get("convId")
        if it["name"] == spec or (cid and (cid == spec or f"c_{cid}" == spec or f"ent:{it['acct']}:{cid}" == spec)):
            return it
    info = parse_fleet_url(spec)
    if info.surface == SURFACE_ENTERPRISE and info.task_id:
        return {
            "name": f"u{int(info.acct or 0)}_{info.task_id[:6]}",
            "acct": int(info.acct or 0),
            "convId": info.task_id,
            "project": None,
            "surface": SURFACE_ENTERPRISE,
            "url": spec,
        }
    m_ent = re.match(r"^ent:(\d+):([0-9]+)$", spec)
    if m_ent:
        acct, cid = int(m_ent.group(1)), m_ent.group(2)
        return {"name": f"u{acct}_{cid[:6]}", "acct": acct, "convId": cid, "project": None, "surface": SURFACE_ENTERPRISE}
    m = re.match(r"^(?:https://gemini\.google\.com)?/u/(\d+)/app/([0-9a-f]+)", spec)
    if m:
        acct, cid = int(m.group(1)), m.group(2)
        return {"name": f"u{acct}_{cid[:6]}", "acct": acct, "convId": cid, "project": None}
    m2 = re.match(r"^(\d+):([0-9a-f]+)$", spec)
    if m2:
        acct, cid = int(m2.group(1)), m2.group(2)
        return {"name": f"u{acct}_{cid[:6]}", "acct": acct, "convId": cid, "project": None}
    raise SystemExit(f"Unknown conversation target: {spec}")


def mark_acked(acct: int, conv_id: str, resp_id: str, name: str = "", *, actor: str = "cli") -> None:
    """Record a downloaded/acknowledged response ID, log the ack action, and flip the live panel card to ``IDLE``."""
    cid = str(conv_id).replace("c_", "", 1)
    ev = make_action_history_entry(
        "acked",
        f"Acknowledged deliverable (respId {resp_id})",
        actor=actor,
        meta={"respId": str(resp_id)},
    )
    with state_lock():
        st = load_state()
        key = prefer_state_key(st.get("convs"), int(acct), cid)
        st.setdefault("acked", {})[key] = {
            "name": name,
            "respId": resp_id,
            "ackedTs": int(time.time()),
        }
        cur = st.setdefault("convs", {}).get(key)
        if isinstance(cur, dict):
            cur["history"] = merge_worker_history(archive_turn_into_history(cur), [ev])
        save_state(st)
    broadcast_panel_sync({
        "type": "ACK",
        "acct": int(acct),
        "convId": cid,
        "respId": resp_id,
        "name": name,
        "historyEvent": ev,
    })


def tag_project_sessions(
    project: str,
    *,
    targets: list[str] | None = None,
    all_untagged: bool = False,
    active_only: bool = True,
) -> dict[str, Any]:
    """Assign ``project`` to specified or currently untagged active worker slots atomically."""
    proj = sanitize_project_name(project)
    assert proj is not None
    want_set = set(targets or [])
    tagged: list[str] = []
    with state_lock():
        entries = load_sessions_raw()
        st = load_state()
        convs = st.setdefault("convs", {})
        for e in entries:
            cid = e.get("convId")
            if not cid:
                continue
            key = prefer_state_key(convs, int(e["acct"]), str(cid))
            c = convs.get(key, {})
            if want_set and e["name"] not in want_set and cid not in want_set:
                continue
            if all_untagged and e.get("project"):
                continue
            if active_only and not want_set and c.get("kind") in ("DONE_ACKED", "DONE_WAIT", "IDLE", "FREE"):
                continue
            e["project"] = proj
            if key in convs:
                convs[key]["project"] = proj
            tagged.append(e["name"])
        save_sessions_raw(entries)
        save_state(st)
    return {"ok": True, "project": proj, "taggedCount": len(tagged), "tagged": tagged}


def sync_from_panel() -> dict[str, Any]:
    """Import newly provisioned workers from Fleet Panel ``localStorage`` into ``SESSIONS_FILE``."""
    try:
        raw = ab_eval(
            f"""(() => {{
              const s = localStorage.getItem({json.dumps(PANEL_STORAGE_KEY)});
              if (!s) return JSON.stringify({{ ok: false, reason: 'no_storage' }});
              const d = JSON.parse(s);
              const out = [];
              for (const v of Object.values(d.sessions || {{}})) {{
                if (v && (v.convId || v.name)) {{
                  out.push({{
                    name: v.name,
                    acct: Number(v.acct),
                    convId: v.convId ? String(v.convId).replace(/^c_/, '') : null,
                    project: v.convId && v.project ? String(v.project) : null,
                    surface: v.surface || null,
                    agentId: v.agentId || null,
                  }});
                }}
              }}
              return JSON.stringify({{ ok: true, sessions: out }});
            }})()""",
            timeout=15,
        )
    except Exception as exc:
        return {"ok": False, "err": str(exc)}
    if not isinstance(raw, dict) or not raw.get("ok"):
        return raw if isinstance(raw, dict) else {"ok": False}

    with state_lock():
        existing = load_sessions_raw()
        by_name = {(int(e["acct"]), str(e["name"])): e for e in existing}
        by_cid = {(int(e["acct"]), str(e["convId"])): e for e in existing if e.get("convId")}
        added = []
        for entry in raw.get("sessions") or []:
            acct = int(entry["acct"])
            cid = str(entry["convId"]) if entry.get("convId") else None
            name = str(entry.get("name") or (f"u{acct}_{cid[:6]}" if cid else f"u{acct}_slot"))
            proj = sanitize_project_name(entry.get("project")) if cid else None
            if (acct, name) not in by_name and (not cid or (acct, cid) not in by_cid):
                rec = {"name": name, "acct": acct, "convId": cid, "project": proj}
                if entry.get("surface") in (SURFACE_CONSUMER, SURFACE_ENTERPRISE):
                    rec["surface"] = entry["surface"]
                if entry.get("agentId"):
                    rec["agentId"] = str(entry["agentId"])
                existing.append(rec)
                by_name[(acct, name)] = rec
                if cid:
                    by_cid[(acct, cid)] = rec
                added.append(rec)
        if added:
            save_sessions_raw(existing)
    return {"ok": True, "added": added, "total": len(existing)}


def push_state_to_panel(
    rows: list[dict[str, Any]],
    *,
    force_target: bool = False,
    replace: bool = False,
    project: str | None = None,
) -> dict[str, Any]:
    """Push hydrated live worker state to the mounted Fleet Control Panel (never wiping known states)."""
    if not rows:
        return {"ok": True, "pushed": 0}
    proj_filter = sanitize_project_name(project)
    eff_replace = bool(replace)
    replace_project = proj_filter if replace and proj_filter is not None else None
    st = load_state()
    acked = st.get("acked", {})
    convs = st.get("convs", {})
    reg_by_name = {(int(e["acct"]), str(e["name"])): e for e in load_sessions_raw()}
    payload = []
    for r in rows:
        acct = int(r["acct"])
        name = str(r["name"])
        cid = r.get("convId")
        reg = reg_by_name.get((acct, name))
        if not cid:
            payload.append({
                "acct": acct,
                "convId": None,
                "name": name,
                "project": None,
                "kind": "FREE",
                "candState": None,
                "respId": None,
                "stepCount": 0,
                "lastStep": "",
                "steps": [],
                "respTail": "",
                "respFull": "",
                "dlUrls": [],
                "zipNames": [],
                "lastChangeTs": r.get("lastChangeTs"),
                "ackedRespId": None,
            })
            continue
        surface = str((reg or {}).get("surface") or r.get("surface") or SURFACE_CONSUMER)
        key = state_key(acct, str(cid), surface)
        if key not in convs and f"{acct}:{cid}" in convs:
            key = f"{acct}:{cid}"
            surface = SURFACE_CONSUMER
        persisted = convs.get(key, {})
        ack_entry = acked.get(key)
        ack_rid = ack_entry.get("respId") if isinstance(ack_entry, dict) else (ack_entry if isinstance(ack_entry, str) else None)
        raw_kind = r.get("kind") or persisted.get("kind") or ""
        row_proj = sanitize_project_name(
            r.get("project") or (reg.get("project") if reg else None) or persisted.get("project")
        )
        merged_history = merge_worker_history(
            archive_turn_into_history(persisted),
            r.get("history") if isinstance(r.get("history"), list) else [],
        )
        eff_resp_id = r.get("respId") or persisted.get("respId")
        same_persisted_resp = bool(eff_resp_id and persisted.get("respId") == eff_resp_id)
        dl_urls = list(r.get("dlUrls") or [])
        if not dl_urls and same_persisted_resp and persisted.get("dlUrls"):
            dl_urls = list(persisted.get("dlUrls") or [])
        zip_names = list(r.get("zipNames") or [])[:6]
        if not zip_names and same_persisted_resp and persisted.get("zipNames"):
            zip_names = list(persisted.get("zipNames") or [])[:6]
        cand_state = r.get("candState") if r.get("candState") is not None else (persisted.get("candState") if same_persisted_resp else None)
        prompt_head = r.get("promptHead") if r.get("promptHead") is not None else (persisted.get("promptHead") if same_persisted_resp else "")
        step_count = int(r["stepCount"]) if r.get("stepCount") is not None else (int(persisted.get("stepCount") or 0) if same_persisted_resp else 0)
        last_step = r.get("lastStep") if r.get("lastStep") is not None else (persisted.get("lastStep") if same_persisted_resp else "")
        steps_list = list(r["steps"]) if isinstance(r.get("steps"), list) else (list(persisted.get("steps") or []) if same_persisted_resp else [])
        resp_tail = r.get("respTail") if r.get("respTail") is not None else (persisted.get("respTail") if same_persisted_resp else "")
        resp_full = r.get("respFull") if r.get("respFull") is not None else (persisted.get("respFull") if same_persisted_resp else "")
        payload.append({
            "acct": acct,
            "convId": str(cid),
            "name": name,
            "project": row_proj,
            "kind": str(raw_kind) if raw_kind else "UNKNOWN",
            "candState": cand_state,
            "respId": eff_resp_id,
            "promptHead": str(prompt_head or "")[:200],
            "stepCount": step_count,
            "lastStep": str(last_step or "")[:120],
            "steps": steps_list,
            "respTail": str(resp_tail or "")[:240],
            "respFull": str(resp_full or "")[-10000:],
            "dlUrls": dl_urls,
            "zipNames": zip_names,
            "tsSec": r.get("tsSec") if r.get("tsSec") is not None else (persisted.get("tsSec") if same_persisted_resp else None),
            "firstSeenTs": r.get("firstSeenTs") if r.get("firstSeenTs") is not None else (persisted.get("firstSeenTs") if same_persisted_resp else None),
            "lastChangeTs": r.get("lastChangeTs") or (persisted.get("lastChangeTs") if same_persisted_resp else None),
            "ackedRespId": ack_rid,
            "history": merged_history,
        })
        if surface == SURFACE_ENTERPRISE:
            payload[-1]["surface"] = SURFACE_ENTERPRISE
            payload[-1]["storageKey"] = key
            agent_id = str((reg or {}).get("agentId") or r.get("agentId") or persisted.get("agentId") or "")
            if agent_id:
                payload[-1]["agentId"] = agent_id
    js = f"""(() => {{
      const sessions = {json.dumps(payload)};
      const opts = {{ forceTarget: {json.dumps(force_target)}, replace: {json.dumps(eff_replace)}, replaceProject: {json.dumps(replace_project)}, liveUpdate: true }};
      let direct = null;
      try {{
        if (window.__ZED_FLEET_PANEL__?.seedSessions) {{
          direct = window.__ZED_FLEET_PANEL__.seedSessions(sessions, opts);
        }}
      }} catch (e) {{ direct = {{ err: String(e) }}; }}
      try {{
        const ch = new BroadcastChannel({json.dumps(PANEL_SYNC_CHANNEL)});
        ch.postMessage({{ type: 'SYNC_STATE', sessions, forceTarget: opts.forceTarget, replace: opts.replace, replaceProject: opts.replaceProject, liveUpdate: true }});
        ch.close();
      }} catch (_) {{}}
      return JSON.stringify({{ ok: true, pushed: sessions.length, direct }});
    }})()"""
    try:
        res = ab_eval(js, timeout=20, retries=1)
        return res if isinstance(res, dict) else {"ok": True, "pushed": len(payload)}
    except Exception as exc:
        return {"ok": False, "err": str(exc)}


def push_hydrated_state_to_panel(
    *,
    project: str | None = None,
    include_free: bool = True,
    force_target: bool = False,
    replace: bool = False,
) -> dict[str, Any]:
    """Push fully hydrated disk state (never bare ``kind=UNKNOWN`` shells) to the live panel."""
    items = load_tracked_conversations(project=project, include_free=include_free)
    return push_state_to_panel(items, force_target=force_target, replace=replace, project=project)
