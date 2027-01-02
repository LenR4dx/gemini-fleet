"""Heterogeneous capability-aware scheduler and server-directed cooldown ledger."""

from __future__ import annotations

import json
import time
from typing import Any

from .config import STATE_DIR, atomic_write_json, read_json, state_lock

ACCOUNT_COOLDOWNS_FILE = STATE_DIR / "account_cooldowns.json"
ACCOUNT_LIMITS_FILE = STATE_DIR / "account_limits.json"
SCHEDULER_POLICY_FILE = STATE_DIR / "scheduler_policy.json"

DEFAULT_SCHEDULER_POLICY: dict[str, Any] = {
    "enterpriseAutoDispatch": False,
    "disabledWebSlots": [],
    "reserveWeeklyPct": 0.0,
    "reserveFiveHourPct": 0.0,
}

DEFAULT_CONCURRENCY_BY_SURFACE: dict[str, int] = {
    "enterprise": 2,
    "consumer": 2,
}

# Canonical model families ordered from highest capability to lightweight fallback.
_MODEL_PRIORITY = ("carbon", "neon", "hydrogen", "helium", "auto")

_MODEL_ALIAS_MAP: dict[str, str] = {
    "4 carbon": "carbon",
    "carbon": "carbon",
    "ultra": "carbon",
    "gemini carbon": "carbon",
    "gemini-4-carbon": "carbon",
    "mode_category_ultra": "carbon",
    "4 neon": "neon",
    "neon": "neon",
    "gemini neon": "neon",
    "gemini-4-neon": "neon",
    "mode_category_pro": "neon",
    "4 hydrogen": "hydrogen",
    "hydrogen": "hydrogen",
    "fast": "hydrogen",
    "gemini hydrogen": "hydrogen",
    "gemini-4-hydrogen-fast": "hydrogen",
    "mode_category_fast": "hydrogen",
    "helium": "helium",
    "gemini helium": "helium",
    "gemini-helium": "helium",
    "auto": "auto",
    "lite": "auto",
    "mode_category_flash_lite": "auto",
}

_CANONICAL_WEB_LABEL: dict[str, str] = {
    "carbon": "4 Carbon",
    "neon": "4 Neon",
    "hydrogen": "4 Hydrogen",
    "helium": "Helium",
    "auto": "Auto",
}


def parse_retry_after(value: Any, *, default_secs: float = 180.0, max_secs: float = 86400.0) -> float:
    """Parse numeric Retry-After seconds safely, clamping to a sensible bound."""
    try:
        secs = float(value)
    except (TypeError, ValueError):
        return float(default_secs)
    if secs <= 0:
        return float(default_secs)
    return min(float(max_secs), secs)


def load_scheduler_policy() -> dict[str, Any]:
    """Load scheduler policy controlling opt-in Enterprise auto-dispatch and quota reserve floors."""
    raw = read_json(SCHEDULER_POLICY_FILE, None)
    policy = dict(DEFAULT_SCHEDULER_POLICY)
    policy["disabledWebSlots"] = []
    if not isinstance(raw, dict):
        return policy
    if isinstance(raw.get("enterpriseAutoDispatch"), bool):
        policy["enterpriseAutoDispatch"] = raw["enterpriseAutoDispatch"]
    if isinstance(raw.get("disabledWebSlots"), list):
        slots = sorted({int(x) for x in raw["disabledWebSlots"] if type(x) is int and x >= 0})
        policy["disabledWebSlots"] = slots
    for field in ("reserveWeeklyPct", "reserveFiveHourPct"):
        val = raw.get(field)
        if isinstance(val, (int, float)) and not isinstance(val, bool) and 0.0 <= float(val) <= 100.0:
            policy[field] = round(float(val), 2)
    return policy


def save_scheduler_policy(updates: dict[str, Any]) -> dict[str, Any]:
    """Persist validated scheduler policy changes under the state lock."""
    with state_lock():
        policy = load_scheduler_policy()
        if "enterpriseAutoDispatch" in updates:
            if not isinstance(updates["enterpriseAutoDispatch"], bool):
                raise ValueError("enterpriseAutoDispatch must be a boolean")
            policy["enterpriseAutoDispatch"] = updates["enterpriseAutoDispatch"]
        if "disabledWebSlots" in updates:
            raw_slots = updates["disabledWebSlots"]
            if not isinstance(raw_slots, list) or not all(type(x) is int and x >= 0 for x in raw_slots):
                raise ValueError("disabledWebSlots must be a list of non-negative integers")
            policy["disabledWebSlots"] = sorted(set(raw_slots))
        for field in ("reserveWeeklyPct", "reserveFiveHourPct"):
            if field in updates:
                val = updates[field]
                if not isinstance(val, (int, float)) or isinstance(val, bool) or not (0.0 <= float(val) <= 95.0):
                    raise ValueError(f"{field} must be between 0 and 95")
                policy[field] = round(float(val), 2)
        atomic_write_json(SCHEDULER_POLICY_FILE, policy)
        return policy


def load_account_limits() -> dict[str, Any]:
    """Load optional per-account/slot concurrency limits; defaults are conservative."""
    raw = read_json(ACCOUNT_LIMITS_FILE, None)
    if not isinstance(raw, dict):
        return {"byAccountKey": {}, "bySlot": {}, "bySurface": dict(DEFAULT_CONCURRENCY_BY_SURFACE)}
    by_surface = dict(DEFAULT_CONCURRENCY_BY_SURFACE)
    if isinstance(raw.get("bySurface"), dict):
        for k, v in raw["bySurface"].items():
            if k in ("consumer", "enterprise") and isinstance(v, int) and 1 <= v <= 15:
                by_surface[k] = v
    return {
        "byAccountKey": raw.get("byAccountKey") if isinstance(raw.get("byAccountKey"), dict) else {},
        "bySlot": raw.get("bySlot") if isinstance(raw.get("bySlot"), dict) else {},
        "bySurface": by_surface,
    }


def _limit_for_web_account(account: dict[str, Any], limits: dict[str, Any]) -> int:
    key = str(account.get("accountKey") or "")
    slot = str(account.get("acct") if account.get("acct") is not None else "")
    surface = str(account.get("surface") or "consumer")
    by_key = limits.get("byAccountKey") or {}
    if key and isinstance(by_key.get(key), int) and 1 <= by_key[key] <= 15:
        return int(by_key[key])
    by_slot = limits.get("bySlot") or {}
    if slot and isinstance(by_slot.get(slot), int) and 1 <= by_slot[slot] <= 15:
        return int(by_slot[slot])
    by_surface = limits.get("bySurface") or DEFAULT_CONCURRENCY_BY_SURFACE
    return int(by_surface.get(surface, 2))


def record_cooldown(
    target_key: str,
    duration_secs: float,
    reason: str = "",
    *,
    retry_after: Any = None,
    now: float | None = None,
) -> dict[str, Any]:
    """Persist a server-directed cooldown without bypassing rate limits."""
    secs = parse_retry_after(retry_after, default_secs=duration_secs) if retry_after is not None else max(1.0, min(86400.0, float(duration_secs)))
    cur = time.time() if now is None else float(now)
    entry = {
        "untilTs": round(cur + secs, 3),
        "reason": str(reason or "rate_limited")[:200],
        "recordedTs": int(cur),
        "durationSecs": round(secs, 1),
    }
    with state_lock():
        data = read_json(ACCOUNT_COOLDOWNS_FILE, None)
        if not isinstance(data, dict):
            data = {}
        data[str(target_key)] = entry
        atomic_write_json(ACCOUNT_COOLDOWNS_FILE, data)
    return entry


def get_active_cooldowns(*, now: float | None = None) -> dict[str, dict[str, Any]]:
    """Return active non-expired cooldowns with remaining seconds."""
    cur = time.time() if now is None else float(now)
    raw = read_json(ACCOUNT_COOLDOWNS_FILE, None)
    if not isinstance(raw, dict):
        return {}
    out: dict[str, dict[str, Any]] = {}
    for k, v in raw.items():
        if not isinstance(v, dict):
            continue
        until = float(v.get("untilTs") or 0.0)
        if until > cur:
            out[str(k)] = {**v, "remainingSecs": round(until - cur, 1)}
    return out


def clear_cooldown(target_key: str) -> bool:
    """Explicitly clear one cooldown record."""
    with state_lock():
        raw = read_json(ACCOUNT_COOLDOWNS_FILE, None)
        if not isinstance(raw, dict) or target_key not in raw:
            return False
        raw.pop(target_key, None)
        atomic_write_json(ACCOUNT_COOLDOWNS_FILE, raw)
    return True


def _canonical_family(name: str) -> str:
    low = str(name or "").strip().lower()
    if low in _MODEL_ALIAS_MAP:
        return _MODEL_ALIAS_MAP[low]
    if "carbon" in low:
        return "carbon"
    if "neon" in low:
        return "neon"
    if "hydrogen" in low:
        return "hydrogen"
    if "helium" in low:
        return "helium"
    if low.startswith("auto") or "autom" in low:
        return "auto"
    return low


def _extract_model_entries(verified_models: list[Any]) -> list[dict[str, Any]]:
    """Normalize string or dict model descriptors from Web or AGY probes."""
    out: list[dict[str, Any]] = []
    for item in verified_models or []:
        if isinstance(item, str) and item.strip():
            out.append({"raw": item.strip(), "family": _canonical_family(item), "disabled": False, "id": item.strip()})
        elif isinstance(item, dict):
            if item.get("disabled") or item.get("isDisabled") or item.get("hasUpsell"):
                continue
            label = str(item.get("id") or item.get("model") or item.get("title") or item.get("name") or item.get("modeCategory") or "").strip()
            if not label:
                continue
            # Preserve exact AGY model ID when present.
            fam = _canonical_family(str(item.get("title") or item.get("name") or item.get("modeCategory") or label))
            out.append({"raw": label, "family": fam, "disabled": False, "id": str(item.get("id") or label), "title": str(item.get("title") or item.get("name") or label)})
    return out


def model_supported_on_account(
    requested_model: str | None,
    verified_models: list[Any],
    *,
    is_agy: bool = False,
    effort: str | None = None,
) -> tuple[bool, str | None]:
    """Check whether ``requested_model`` is verified available; pick the best model when omitted."""
    entries = _extract_model_entries(verified_models)
    if not entries:
        return (False, None)
    if requested_model:
        req_low = str(requested_model).strip().lower()
        req_fam = _canonical_family(requested_model)
        # Exact ID match first (important for AGY models like gemini-4-neon-high).
        for e in entries:
            if e["id"].lower() == req_low or e.get("title", "").lower() == req_low:
                return (True, e["id"] if is_agy else (_CANONICAL_WEB_LABEL.get(e["family"]) or e.get("title") or e["id"]))
        for e in entries:
            if e["family"] == req_fam:
                if is_agy:
                    # Prefer matching effort suffix when selecting by family on AGY.
                    want_eff = str(effort or "high").lower()
                    exact = next((x for x in entries if x["family"] == req_fam and x["id"].lower().endswith(f"-{want_eff}")), None)
                    return (True, (exact or e)["id"])
                return (True, _CANONICAL_WEB_LABEL.get(e["family"]) or e.get("title") or e["id"])
        return (False, None)

    # No model explicitly requested: pick highest verified family.
    want_eff = str(effort or "high").lower()
    for fam in _MODEL_PRIORITY:
        matches = [e for e in entries if e["family"] == fam]
        if matches:
            if is_agy:
                exact = next((x for x in matches if x["id"].lower().endswith(f"-{want_eff}")), None)
                return (True, (exact or matches[0])["id"])
            return (True, _CANONICAL_WEB_LABEL.get(fam) or matches[0].get("title") or matches[0]["id"])
    return (True, entries[0]["id"] if is_agy else (entries[0].get("title") or entries[0]["id"]))


def _web_quota_headroom(account: dict[str, Any]) -> tuple[bool, float, str]:
    """Return ``(eligible, headroom_score, reason)`` for a Web account."""
    if account.get("surface") == "enterprise":
        return (True, 50.0, "enterprise_unknown_quota")
    pools = account.get("pools")
    if isinstance(pools, list):
        p5 = next((p for p in pools if isinstance(p, dict) and p.get("poolType") == "GXU_FIVE_HOURLY"), None)
        pw = next((p for p in pools if isinstance(p, dict) and p.get("poolType") == "GXU_WEEKLY"), None)
        pct5 = float(p5["percentageUsed"]) * 100.0 if isinstance(p5, dict) and p5.get("percentageUsed") is not None else None
        pctw = float(pw["percentageUsed"]) * 100.0 if isinstance(pw, dict) and pw.get("percentageUsed") is not None else None
    else:
        pct5 = float(account["pct5h"]) if account.get("pct5h") is not None else None
        pctw = float(account["pctWeekly"]) if account.get("pctWeekly") is not None else None
    if (pct5 is not None and pct5 >= 98.0) or (pctw is not None and pctw >= 98.0):
        return (False, 0.0, "quota_exhausted")
    rem5 = (100.0 - pct5) if pct5 is not None else 50.0
    remw = (100.0 - pctw) if pctw is not None else 50.0
    return (True, min(rem5, remw), "ok")


def plan_heterogeneous_dispatch(
    jobs: list[dict[str, Any]],
    *,
    web_accounts: list[dict[str, Any]] | None = None,
    sessions: list[dict[str, Any]] | None = None,
    pending_creations: list[dict[str, Any]] | None = None,
    agy_profiles: list[dict[str, Any]] | None = None,
    pi_api_ready: list[str] | None = None,
    pi_oauth_ready: list[str] | None = None,
    pacer_state: dict[str, Any] | None = None,
    cooldowns: dict[str, Any] | None = None,
    limits: dict[str, Any] | None = None,
    policy: dict[str, Any] | None = None,
    max_queue_per_profile: int = 1,
) -> dict[str, Any]:
    """Plan fair, capability-verified, quota-aware assignments across heterogeneous lanes."""
    active_limits = limits or load_account_limits()
    active_cooldowns = cooldowns if cooldowns is not None else get_active_cooldowns()
    active_policy = policy if policy is not None else load_scheduler_policy()
    enterprise_auto = bool(active_policy.get("enterpriseAutoDispatch", False))
    disabled_web_slots = {int(x) for x in (active_policy.get("disabledWebSlots") or []) if type(x) is int and x >= 0}
    reserve_weekly = float(active_policy.get("reserveWeeklyPct") or 0.0)
    reserve_5h = float(active_policy.get("reserveFiveHourPct") or 0.0)
    pacer_by_acct = (pacer_state or {}).get("byAcct") if isinstance(pacer_state, dict) else {}
    if not isinstance(pacer_by_acct, dict):
        pacer_by_acct = {}

    # Count currently active Web workers + unresolved pending creations per account.
    web_load: dict[str, int] = {}
    for s in sessions or []:
        if not isinstance(s, dict):
            continue
        if s.get("convId") or s.get("pendingOperation"):
            k = str(s.get("accountKey") or f"slot:{s.get('acct')}")
            web_load[k] = web_load.get(k, 0) + 1
    for op in pending_creations or []:
        if not isinstance(op, dict):
            continue
        if op.get("status") in ("in_flight", "unknown") and not op.get("parentTaskId"):
            k = str(op.get("accountKey") or f"slot:{op.get('acct')}")
            web_load[k] = web_load.get(k, 0) + 1

    agy_load: dict[str, int] = {}
    pi_load: dict[str, int] = {}
    web_planned_this_batch: dict[str, int] = {}

    # Stable priority sort (highest priority first).
    indexed_jobs = list(enumerate(jobs))
    indexed_jobs.sort(key=lambda pair: (-int(pair[1].get("priority") or 0), pair[0]))

    assignments: list[dict[str, Any]] = []
    unassigned: list[dict[str, Any]] = []

    for idx, job in indexed_jobs:
        job_id = job.get("id") if job.get("id") is not None else idx
        req_model = job.get("model")
        req_effort = job.get("effort") or "high"
        has_attachments = bool(job.get("attachments"))
        preferred_lane = str(job.get("preferredLane") or "").strip().lower()
        exclude_slots = {int(x) for x in (job.get("excludeSlots") or []) if x is not None}

        candidates: list[tuple[tuple[Any, ...], dict[str, Any]]] = []
        rejection_reasons: list[str] = []

        # 1. Web candidates (Consumer + Enterprise).
        if preferred_lane in ("", "web", "a_web", "consumer", "enterprise"):
            for acct in web_accounts or []:
                if not isinstance(acct, dict):
                    continue
                surface = str(acct.get("surface") or "consumer")
                if preferred_lane in ("consumer", "enterprise") and surface != preferred_lane:
                    continue
                slot = acct.get("acct") if acct.get("acct") is not None else acct.get("fleetSlot")
                if slot is not None and int(slot) in exclude_slots:
                    continue
                if surface == "enterprise" and preferred_lane != "enterprise" and not enterprise_auto:
                    rejection_reasons.append("enterprise_opt_in_only")
                    continue
                if slot is not None and int(slot) in disabled_web_slots and preferred_lane != "enterprise":
                    rejection_reasons.append("slot_disabled")
                    continue
                key = str(acct.get("accountKey") or f"slot:{slot}")
                if acct.get("ok") is False or acct.get("status") not in (None, "DISCOVERED"):
                    rejection_reasons.append("account_unavailable")
                    continue
                if key in active_cooldowns or f"slot:{slot}" in active_cooldowns:
                    rejection_reasons.append("cooldown_active")
                    continue
                if has_attachments and surface != "consumer":
                    rejection_reasons.append("attachments_unsupported")
                    continue
                q_ok, headroom, q_reason = _web_quota_headroom(acct)
                if not q_ok:
                    rejection_reasons.append(q_reason)
                    continue
                if surface == "consumer" and (reserve_weekly > 0.0 or reserve_5h > 0.0):
                    pools = acct.get("pools")
                    if isinstance(pools, list):
                        p5 = next((p for p in pools if isinstance(p, dict) and p.get("poolType") == "GXU_FIVE_HOURLY"), None)
                        pw = next((p for p in pools if isinstance(p, dict) and p.get("poolType") == "GXU_WEEKLY"), None)
                        rem5 = (100.0 - float(p5["percentageUsed"]) * 100.0) if isinstance(p5, dict) and p5.get("percentageUsed") is not None else None
                        remw = (100.0 - float(pw["percentageUsed"]) * 100.0) if isinstance(pw, dict) and pw.get("percentageUsed") is not None else None
                    else:
                        rem5 = (100.0 - float(acct["pct5h"])) if acct.get("pct5h") is not None else None
                        remw = (100.0 - float(acct["pctWeekly"])) if acct.get("pctWeekly") is not None else None
                    if (reserve_weekly > 0.0 and remw is not None and remw < reserve_weekly) or (
                        reserve_5h > 0.0 and rem5 is not None and rem5 < reserve_5h
                    ):
                        rejection_reasons.append("quota_reserve_floor")
                        continue
                limit = _limit_for_web_account({**acct, "acct": slot}, active_limits)
                used = web_load.get(key, 0)
                if used >= limit:
                    rejection_reasons.append("concurrency_limit")
                    continue
                models = acct.get("models") if acct.get("modelsVerified") else []
                m_ok, chosen_model = model_supported_on_account(req_model, models or [], is_agy=False, effort=req_effort)
                if not m_ok:
                    rejection_reasons.append("model_unavailable")
                    continue
                p_info = pacer_by_acct.get(str(slot)) if slot is not None else None
                pacer_ready = True if surface == "enterprise" else (bool(p_info.get("ready", True)) if isinstance(p_info, dict) else True)
                needs_queue = (surface == "consumer") and (not pacer_ready or web_planned_this_batch.get(key, 0) >= 1)
                score = (used, 1 if needs_queue else 0, 0, -headroom, int(slot or 0))
                candidates.append((score, {
                    "jobId": job_id,
                    "lane": "A_web",
                    "service": "web",
                    "acct": int(slot) if slot is not None else None,
                    "accountKey": acct.get("accountKey"),
                    "surface": surface,
                    "model": chosen_model,
                    "effort": req_effort,
                    "queued": needs_queue,
                    "reason": "verified_web_capacity",
                    "job": job,
                }))

        # 2. AGY CLI candidates (skip if job requires Web attachments).
        if not has_attachments and preferred_lane in ("", "agy", "b2_agy"):
            for prof in agy_profiles or []:
                if not isinstance(prof, dict):
                    continue
                pname = str(prof.get("profile") or "")
                if not pname:
                    continue
                if not prof.get("signedIn") or not prof.get("hasGeminiQuota") or prof.get("cooledDown"):
                    rejection_reasons.append("cooldown_active" if prof.get("cooledDown") else "quota_exhausted")
                    continue
                if f"agy:{pname}" in active_cooldowns:
                    rejection_reasons.append("cooldown_active")
                    continue
                wk_rem = prof.get("weeklyRemainingPct")
                h5_rem = prof.get("fiveHourRemainingPct")
                if (reserve_weekly > 0.0 and wk_rem is not None and float(wk_rem) < reserve_weekly) or (
                    reserve_5h > 0.0 and h5_rem is not None and float(h5_rem) < reserve_5h
                ):
                    rejection_reasons.append("quota_reserve_floor")
                    continue
                used = agy_load.get(pname, 0)
                if used >= max(1, int(max_queue_per_profile)):
                    rejection_reasons.append("concurrency_limit")
                    continue
                models = prof.get("availableModels") if prof.get("modelsStatus") == "DISCOVERED" else []
                m_ok, chosen_model = model_supported_on_account(req_model, models or [], is_agy=True, effort=req_effort)
                if not m_ok:
                    rejection_reasons.append("model_unavailable")
                    continue
                headroom = float(prof.get("weeklyRemainingPct") or 0.0)
                score = (used, 0, 1, -headroom, pname)
                candidates.append((score, {
                    "jobId": job_id,
                    "lane": "B2_agy",
                    "service": "agy",
                    "profile": pname,
                    "model": chosen_model,
                    "effort": req_effort,
                    "queued": False,
                    "reason": "verified_agy_quota",
                    "job": job,
                }))

        # 3. Optional Pi lanes (only when enabled & ready and no Web attachments).
        if not has_attachments and preferred_lane in ("", "pi", "pi-api-key", "pi-oauth"):
            for svc, pool in (("pi-api-key", pi_api_ready or []), ("pi-oauth", pi_oauth_ready or [])):
                if preferred_lane in ("pi-api-key", "pi-oauth") and preferred_lane != svc:
                    continue
                for pname in pool:
                    pk = f"{svc}:{pname}"
                    if pk in active_cooldowns:
                        rejection_reasons.append("cooldown_active")
                        continue
                    used = pi_load.get(pk, 0)
                    if used >= max(1, int(max_queue_per_profile)):
                        rejection_reasons.append("concurrency_limit")
                        continue
                    score = (used, 0, 0 if svc == "pi-api-key" else 0, -50.0, pname)
                    candidates.append((score, {
                        "jobId": job_id,
                        "lane": f"B1_{svc}",
                        "service": svc,
                        "profile": pname,
                        "model": req_model,
                        "effort": req_effort,
                        "queued": False,
                        "reason": "enabled_pi_lane",
                        "job": job,
                    }))

        if not candidates:
            # Pick the most informative backpressure reason deterministically.
            primary = "no_eligible_account"
            for r in ("attachments_unsupported", "model_unavailable", "quota_exhausted", "cooldown_active", "concurrency_limit", "enterprise_opt_in_only", "quota_reserve_floor", "slot_disabled", "account_unavailable"):
                if r in rejection_reasons:
                    primary = r
                    break
            unassigned.append({"jobId": job_id, "reason": primary, "allReasons": sorted(set(rejection_reasons))})
            continue

        candidates.sort(key=lambda pair: pair[0])
        chosen = candidates[0][1]
        if chosen["service"] == "web":
            wkey = str(chosen.get("accountKey") or f"slot:{chosen.get('acct')}")
            web_load[wkey] = web_load.get(wkey, 0) + 1
            web_planned_this_batch[wkey] = web_planned_this_batch.get(wkey, 0) + 1
        elif chosen["service"] == "agy":
            agy_load[chosen["profile"]] = agy_load.get(chosen["profile"], 0) + 1
        else:
            pk = f"{chosen['service']}:{chosen['profile']}"
            pi_load[pk] = pi_load.get(pk, 0) + 1
        assignments.append(chosen)

    return {
        "planned": len(assignments),
        "unassigned": len(unassigned),
        "assignments": assignments,
        "unassignedDetails": unassigned,
    }
