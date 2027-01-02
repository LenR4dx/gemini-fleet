"""Injector & CLI controller for the Single-Tab Gemini Fleet Control Panel (``gemini_fleet_panel.js``)."""

from __future__ import annotations

import argparse
import fcntl
import json
import math
import re
import subprocess
import sys
import time
from typing import Any

from ..browser import (
    BrowserSessionDetachedError,
    BrowserWrongOriginError,
    ab_eval,
    ab_tab_list,
    ab_tab_pin,
    ab_tab_select,
    assert_session_daemon_alive,
    ensure_gemini_tab,
    read_session_target,
)
from ..surfaces import SURFACE_CONSUMER, SURFACE_ENTERPRISE, is_allowed_origin, is_fleet_url, state_key
from ..config import (
    BROWSER_SESSION,
    PANEL_BUNDLE_FILE,
    PANEL_SYNC_CHANNEL,
    REPO_ROOT,
    RESOURCES_STATE_FILE,
    ROSTER_FILE,
    SESSIONS_FILE,
    STATE_DIR,
    STATE_FILE,
    atomic_write_json,
    read_json,
)

PANEL_TARGET_FILE = STATE_DIR / "identity_panel_target.json"

_KIND_MAP = {
    "LIVE": "WORKING",
    "DONE_ACKED": "IDLE",
    "DONE_WAIT": "IDLE",
    "DONE_APPROVAL": "APPROVAL",
    "DONE_RESUME": "RESUME",
}


def collect_seed_resources(force_refresh: bool = False, max_age_sec: int = 300) -> dict[str, Any] | None:
    """Load the latest multi-resource survey snapshot, refreshing via ``fleet_resources.py`` if stale."""
    need_refresh = force_refresh or not RESOURCES_STATE_FILE.exists()
    if not need_refresh:
        try:
            need_refresh = (time.time() - RESOURCES_STATE_FILE.stat().st_mtime) > max_age_sec
        except Exception:
            need_refresh = True
    if need_refresh:
        fr_py = REPO_ROOT / "fleet_resources.py"
        if fr_py.is_file():
            try:
                subprocess.run(
                    [sys.executable, str(fr_py), "survey", "--skip-web", "--json"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=35,
                    check=False,
                )
            except Exception:
                pass
    data = read_json(RESOURCES_STATE_FILE, None)
    return data if isinstance(data, dict) else None


def collect_seed_sessions() -> list[dict[str, Any]]:
    """Build hydrated initial session rows from ``SESSIONS_FILE``, ``STATE_FILE``, and ``ROSTER_FILE``."""
    acked_map: dict[str, str] = {}
    conv_state: dict[str, dict[str, Any]] = {}
    st = read_json(STATE_FILE, None)
    if isinstance(st, dict):
        for k, v in (st.get("acked") or {}).items():
            if isinstance(v, dict) and v.get("respId"):
                acked_map[k] = str(v["respId"])
        for k, v in (st.get("convs") or {}).items():
            if isinstance(v, dict):
                conv_state[k] = v

    def build_entry(
        acct: int,
        cid: str | None,
        name: str,
        project: str | None = None,
        surface: str = SURFACE_CONSUMER,
        agent_id: str = "",
        account_key: str = "",
    ) -> dict[str, Any]:
        if not cid:
            return {
                "acct": acct, "convId": None, "name": name, "project": None,
                "kind": "FREE", "candState": None, "respId": None, "stepCount": 0,
                "lastStep": "", "lastChangeTs": None, "firstSeenTs": None,
                "lastPollTs": None, "ackedRespId": None,
            }
        key = state_key(acct, cid, surface)
        cs = conv_state.get(key) or ({} if surface == SURFACE_ENTERPRISE else conv_state.get(f"{acct}:{cid}", {}))
        if surface != SURFACE_ENTERPRISE and key not in conv_state:
            cs = conv_state.get(f"{acct}:{cid}", {})
        raw_k = str(cs.get("kind") or "")
        row = {
            "acct": acct, "convId": cid, "name": name,
            "project": project or cs.get("project") or None,
            "kind": _KIND_MAP.get(raw_k, raw_k or "UNKNOWN"),
            "candState": cs.get("candState"),
            "respId": cs.get("respId"),
            "promptHead": str(cs.get("promptHead") or "")[:200],
            "stepCount": cs.get("stepCount", 0),
            "lastStep": cs.get("lastStep", ""),
            "steps": list(cs.get("steps") or []),
            "respTail": str(cs.get("respTail") or "")[:240],
            "respFull": str(cs.get("respFull") or "")[-10000:],
            "dlUrls": list(cs.get("dlUrls") or []),
            "zipNames": list(cs.get("zipNames") or [])[:6],
            "artifacts": list(cs.get("artifacts") or [])[:100],
            "completeness": cs.get("completeness"),
            "resultSource": cs.get("resultSource"),
            "lastChangeTs": cs.get("lastChangeTs"),
            "firstSeenTs": cs.get("firstSeenTs"),
            "lastPollTs": cs.get("lastPollTs"),
            "ackedRespId": acked_map.get(key) or acked_map.get(f"{acct}:{cid}"),
            "history": list(cs.get("history") or []),
        }
        if account_key:
            row["accountKey"] = account_key
        if surface == SURFACE_ENTERPRISE:
            row["surface"] = SURFACE_ENTERPRISE
            row["storageKey"] = key
            if agent_id or cs.get("agentId"):
                row["agentId"] = str(agent_id or cs.get("agentId") or "")
        return row

    by_slot: dict[tuple[int, str], dict[str, Any]] = {}
    seen_cids: set[tuple[int, str]] = set()
    extra = read_json(SESSIONS_FILE, None)
    if isinstance(extra, dict):
        for entry in extra.get("sessions", []):
            acct = int(entry["acct"])
            raw_cid = entry.get("convId")
            cid = str(raw_cid).replace("c_", "", 1) if raw_cid else None
            name = str(entry.get("name") or (f"u{acct}_{cid[:6]}" if cid else f"u{acct}_slot"))
            proj = str(entry["project"]) if cid and entry.get("project") else None
            surface = str(entry.get("surface") or SURFACE_CONSUMER)
            by_slot[(acct, name)] = build_entry(
                acct, cid, name, project=proj, surface=surface, agent_id=str(entry.get("agentId") or ""),
                account_key=str(entry.get("accountKey") or ""),
            )
            if cid:
                seen_cids.add((acct, cid))

    roster = read_json(ROSTER_FILE, None)
    if isinstance(roster, dict):
        for entry in roster.get("tabs", []):
            m = re.match(r"^https://gemini\.google\.com/u/(\d+)/app/([0-9a-f]+)", str(entry.get("url") or ""))
            if m:
                acct, cid = int(m.group(1)), m.group(2)
                name = str(entry.get("name") or f"u{acct}_{cid[:6]}")
                if (acct, cid) not in seen_cids and (acct, name) not in by_slot:
                    by_slot[(acct, name)] = build_entry(acct, cid, name, project=entry.get("project"))
                    seen_cids.add((acct, cid))
    return sorted(by_slot.values(), key=lambda x: (x["acct"], x["name"]))


def refresh_all_worker_statuses() -> dict[str, Any]:
    """Poll live status of ALL active tracked Web UI workers without acking/dropping pending downloads."""
    from ..backend.rpc import backend_scan
    from ..backend.state import load_tracked_conversations
    from ..backend.watcher import classify_and_update_state
    from ..identities import IDENTITIES_FILE

    items = load_tracked_conversations(project=None, include_free=False)
    unbound = 0
    if IDENTITIES_FILE.exists():
        unbound = sum(1 for item in items if not item.get("accountKey"))
        items = [item for item in items if item.get("accountKey")]
    if not items:
        return {"ok": True, "scanned": 0, "unbound": unbound, "pendingDownloads": []}
    raw = backend_scan(items, spacing_ms=120)
    enriched = classify_and_update_state(raw)
    pending_downloads = [
        {
            "name": str(r.get("name") or ""),
            "project": r.get("project"),
            "acct": int(r["acct"]),
            "convId": str(r.get("convId") or ""),
            "respId": r.get("respId"),
            "zipNames": list(r.get("zipNames") or [])[:6],
            "dlUrls": list(r.get("dlUrls") or []),
        }
        for r in enriched
        if r.get("kind") == "DONE+DL" and not r.get("isAcked") and r.get("dlUrls")
    ]
    return {"ok": True, "scanned": len(enriched), "unbound": unbound, "pendingDownloads": pending_downloads}


def cmd_inject(args: argparse.Namespace) -> int:
    if not PANEL_BUNDLE_FILE.exists():
        print(f"Missing panel bundle: {PANEL_BUNDLE_FILE}", file=sys.stderr)
        return 1
    src = PANEL_BUNDLE_FILE.read_text(encoding="utf-8")

    prev_tab_idx: str | None = None
    if args.target_url:
        tabs = ab_tab_list(args.session)
        for i, t in enumerate(tabs):
            if t.get("active"):
                prev_tab_idx = str(t.get("tabId") or t.get("targetId") or i)
                break
        want = args.target_url
        matched_sel: str | None = None
        for i, t in enumerate(tabs):
            u = str(t.get("url") or "")
            if want.startswith("exact:"):
                if u.rstrip("/") == want[len("exact:"):].rstrip("/"):
                    matched_sel = str(t.get("tabId") or t.get("targetId") or i)
                    break
            elif want in u:
                matched_sel = str(t.get("tabId") or t.get("targetId") or i)
                break
        if not matched_sel:
            print(f"No tab matching {want!r} found among {len(tabs)} tabs.", file=sys.stderr)
            return 2
        ab_tab_pin(matched_sel, args.session)
        time.sleep(0.5)
    else:
        # Always bind & stickily pin a https://gemini.google.com tab BEFORE running any eval
        # so attaching while an unrelated/throttled tab is active never wedges agent-browser.
        try:
            ensure_gemini_tab(args.session, open_if_missing=True, pin=True)
        except (BrowserSessionDetachedError, BrowserWrongOriginError) as exc:
            print(f"Refusing to inject: {exc}", file=sys.stderr)
            return 2

    try:
        chk = ab_eval(
            "JSON.stringify({ origin: location.origin, href: location.href, ready: document.readyState })",
            session=args.session, use_stdin=True, timeout=30, retries=0,
        )
        if not isinstance(chk, dict) or not is_allowed_origin(str(chk.get("origin") or "")):
            print(f"Refusing to inject: attached tab is not a Fleet origin ({chk})", file=sys.stderr)
            return 2

        from ..identities import IDENTITIES_FILE
        identity_mode = IDENTITIES_FILE.exists()
        ab_eval(f"(() => {{ window.__ZED_FLEET_IDENTITY_MODE__ = {json.dumps(identity_mode)}; return true; }})()",
                session=args.session, timeout=15, retries=0)

        if not args.target_url:
            # Stickily pin and keep-live the current Gemini hub tab so user browsing
            # in other tabs never causes agent-browser to drift off the panel tab.
            for t in ab_tab_list(args.session):
                if t.get("active"):
                    cur_ref = str(t.get("targetId") or t.get("tabId") or "").strip()
                    if cur_ref:
                        try:
                            ab_tab_pin(cur_ref, args.session)
                        except Exception:
                            pass
                    break

        refresh_summary: dict[str, Any] | None = None
        if not getattr(args, "no_refresh_statuses", False):
            try:
                refresh_summary = refresh_all_worker_statuses()
            except Exception as exc:
                refresh_summary = {"ok": False, "error": str(exc), "scanned": 0, "pendingDownloads": []}

        should_seed = bool(args.seed or not getattr(args, "no_refresh_statuses", False))
        if should_seed:
            seed = [] if identity_mode else collect_seed_sessions()
            just_scanned_ms = int(time.time() * 1000) if (refresh_summary and refresh_summary.get("ok") and refresh_summary.get("scanned", 0) > 0) else 0
            ab_eval(
                f"(() => {{ window.__ZED_FLEET_SEED__ = {json.dumps(seed)}; "
                f"window.__ZED_FLEET_JUST_SCANNED__ = {just_scanned_ms}; return {len(seed)}; }})()",
                session=args.session, use_stdin=True, timeout=30, retries=0,
            )
            resources = collect_seed_resources(
                force_refresh=bool(args.refresh_resources or not getattr(args, "no_refresh_statuses", False)),
            )
            if resources:
                ab_eval(
                    f"(() => {{ window.__ZED_FLEET_RESOURCES__ = {json.dumps(resources)}; return 1; }})()",
                    session=args.session, use_stdin=True, timeout=30, retries=0,
                )

        ab_eval(src, session=args.session, use_stdin=True, timeout=30, retries=0)
        if args.wait_secs > 0:
            time.sleep(args.wait_secs)
        st = ab_eval(
            "JSON.stringify(window.__ZED_FLEET_PANEL__?.getState?.() || null)",
            session=args.session, use_stdin=True, timeout=30, retries=0,
        )
        if identity_mode and isinstance(st, dict) and st.get("identityMode"):
            current = read_session_target(args.session) or {}
            target_id = str(current.get("targetId") or "")
            if target_id:
                atomic_write_json(PANEL_TARGET_FILE, {"session": args.session, "targetId": target_id})
        out: dict[str, Any] = {"ok": True, "injectedOn": chk.get("href"), "panelState": st}
        if refresh_summary is not None:
            out["statusRefresh"] = {
                "ok": bool(refresh_summary.get("ok")),
                "scanned": int(refresh_summary.get("scanned") or 0),
                "pendingDownloadsCount": len(refresh_summary.get("pendingDownloads") or []),
                "pendingDownloads": refresh_summary.get("pendingDownloads") or [],
            }
            if refresh_summary.get("error"):
                out["statusRefresh"]["error"] = refresh_summary["error"]
        print(json.dumps(out, indent=2))
        return 0
    finally:
        if args.restore_tab and prev_tab_idx is not None:
            try:
                ab_tab_select(prev_tab_idx, args.session)
            except Exception:
                pass


def cmd_status(args: argparse.Namespace) -> int:
    st = ab_eval(
        "JSON.stringify(window.__ZED_FLEET_PANEL__?.getState?.() || { installed: false })",
        session=args.session, use_stdin=True, timeout=30, retries=0,
    )
    print(json.dumps(st, indent=2))
    return 0


def cmd_seed(args: argparse.Namespace) -> int:
    from ..identities import IDENTITIES_FILE
    if IDENTITIES_FILE.exists():
        print(json.dumps({"ok": False, "error": "use_sync_dashboard_for_identity_bound_panel"}))
        return 1
    seed = collect_seed_sessions()
    res = ab_eval(
        f"JSON.stringify(window.__ZED_FLEET_PANEL__?.seedSessions?.({json.dumps(seed)}) || {{ ok: false }})",
        session=args.session, use_stdin=True, timeout=30, retries=0,
    )
    print(json.dumps(res, indent=2))
    return 0


def cmd_sync_resources(args: argparse.Namespace) -> int:
    # Single-instance non-blocking guard: prevent 15s background reaper ticks from
    # piling up concurrent sync-resources processes behind the agent-browser socket.
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    lock_path = STATE_DIR / "sync_resources.lock"
    lock_fd = lock_path.open("a+")
    try:
        try:
            fcntl.flock(lock_fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(json.dumps({"ok": False, "skipped": "sync_already_in_flight"}))
            return 0

        resources = collect_seed_resources(force_refresh=args.refresh)
        if not resources:
            print(json.dumps({"ok": False, "error": "no resources snapshot available"}))
            return 1

        # Fail fast without touching CDP when browser session is detached or bound to
        # an unrelated non-Gemini tab (which could block Runtime.evaluate).
        try:
            assert_session_daemon_alive(args.session)
        except BrowserSessionDetachedError as exc:
            print(json.dumps({"ok": False, "skipped": "session_detached", "detail": str(exc)}))
            return 0
        tgt = read_session_target(args.session)
        if tgt:
            cur_url = str(tgt.get("url") or "").strip()
            if cur_url and not is_fleet_url(cur_url):
                print(json.dumps({"ok": False, "skipped": "non_gemini_target", "url": cur_url}))
                return 0

        js = (
            f"(() => {{ const res = {json.dumps(resources)}; "
            f"try {{ const ch = new BroadcastChannel({json.dumps(PANEL_SYNC_CHANNEL)}); "
            "ch.postMessage({ type: 'RESOURCES_UPDATE', resources: res }); ch.close(); } catch (_) {} "
            "return JSON.stringify(window.__ZED_FLEET_PANEL__?.updateResources?.(res) || { ok: true, broadcastOnly: true }); })()"
        )
        res = ab_eval(js, session=args.session, use_stdin=True, timeout=12, retries=0)
        print(json.dumps(res, indent=2))
        return 0
    finally:
        try:
            fcntl.flock(lock_fd.fileno(), fcntl.LOCK_UN)
        except Exception:
            pass
        lock_fd.close()


def cmd_sync_dashboard(args: argparse.Namespace) -> int:
    """Push identity-bound local snapshots directly to one mounted panel target."""
    from ..account_dispatch import list_pending_creations
    from ..account_quota import identity_quotas
    from ..identities import identity_target_snapshot, scoped_eval
    from ..scheduler import get_active_cooldowns

    if args.session != BROWSER_SESSION:
        print(json.dumps({"ok": False, "error": "unsupported_browser_session"}))
        return 1
    try:
        panel = read_json(PANEL_TARGET_FILE, None)
        if not isinstance(panel, dict) or panel.get("session") != args.session or not panel.get("targetId"):
            print(json.dumps({"ok": False, "error": "panel_not_found"}))
            return 1
        panel_id = str(panel["targetId"])
        targets = identity_target_snapshot(session=args.session)
        panel_target = next((t for t in targets if t.get("targetId") == panel_id), None)
        if not panel_target:
            print(json.dumps({"ok": False, "error": "panel_identity_unavailable"}))
            return 1
        quotas = identity_quotas()
        refresh_all_worker_statuses()
        keys_by_slot: dict[int, list[str]] = {}
        for quota in quotas:
            if isinstance(quota.get("acct"), int) and quota.get("accountKey"):
                keys_by_slot.setdefault(quota["acct"], []).append(quota["accountKey"])
        sessions = collect_seed_sessions()
        bound_sessions = [s for s in sessions if s.get("accountKey") and keys_by_slot.get(s.get("acct")) == [s.get("accountKey")]]
        payload = {
            "accounts": quotas,
            "sessions": bound_sessions,
            "pendingCreations": list_pending_creations(),
            "cooldowns": get_active_cooldowns(),
            "bridgeActive": bool(getattr(args, "_bridge_active", False)),
            "resources": collect_seed_resources(force_refresh=bool(args.refresh_resources)),
        }
        js = "(() => window.__ZED_FLEET_PANEL__?.applyIdentitySnapshot?.(" + json.dumps(payload) + ") || {ok:false,error:'identity_panel_not_mounted'})()"
        result = scoped_eval(panel_target["identity"], js, session=args.session, timeout=30, targets=[panel_target])
        if isinstance(result, dict):
            result["omittedUnboundSessions"] = len(sessions) - len(bound_sessions)
        print(json.dumps(result, indent=2))
        return 0 if isinstance(result, dict) and result.get("ok") else 1
    except (RuntimeError, OSError, subprocess.SubprocessError):
        print(json.dumps({"ok": False, "error": "dashboard_sync_failed"}))
        return 1


def poll_and_process_panel_actions(session: str = BROWSER_SESSION) -> tuple[int, bool]:
    """Drain queued UI actions from the mounted panel and execute them idempotently."""
    from ..identities import identity_target_snapshot, scoped_eval
    from .actions import execute_ui_action

    if session != BROWSER_SESSION:
        return (0, False)
    panel = read_json(PANEL_TARGET_FILE, None)
    if not isinstance(panel, dict) or panel.get("session") != session or not panel.get("targetId"):
        return (0, False)
    panel_id = str(panel["targetId"])
    targets = identity_target_snapshot(session=session)
    panel_target = next((t for t in targets if t.get("targetId") == panel_id), None)
    if not panel_target:
        return (0, False)
    actions = scoped_eval(
        panel_target["identity"],
        "(() => window.__ZED_FLEET_PANEL__?.drainUiActions?.() || [])()",
        session=session, timeout=15, targets=[panel_target],
    )
    if not isinstance(actions, list) or not actions:
        return (0, False)
    handled = 0
    refresh_requested = False
    for action in actions:
        result = execute_ui_action(action)
        handled += 1
        if result.get("refreshRequested") or str(result.get("type") or "") in (
            "NEW_WORKER", "FOLLOWUP_PROMPT", "ABORT_WORKER", "RELEASE_WORKER", "CONFIRM_APPROVAL", "RECONCILE_CLEAR"
        ):
            refresh_requested = True
        aid = str(result.get("actionId") or "")
        js = f"(() => window.__ZED_FLEET_PANEL__?.applyUiActionResult?.({json.dumps(aid)}, {json.dumps(result)}) || {{ok:false}})()"
        try:
            scoped_eval(panel_target["identity"], js, session=session, timeout=15, targets=[panel_target])
        except RuntimeError:
            pass
    return (handled, refresh_requested)


def cmd_process_actions(args: argparse.Namespace) -> int:
    try:
        handled, refresh = poll_and_process_panel_actions(args.session)
        print(json.dumps({"ok": True, "handled": handled, "refreshRequested": refresh}, indent=2))
        if refresh and getattr(args, "sync_if_needed", False):
            args._bridge_active = True
            cmd_sync_dashboard(args)
        return 0
    except RuntimeError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}))
        return 1


def cmd_watch_dashboard(args: argparse.Namespace) -> int:
    """Periodically synchronize the mounted panel and process UI bridge actions."""
    if not math.isfinite(args.interval) or args.interval < 60:
        print(json.dumps({"ok": False, "error": "interval_must_be_at_least_60_seconds"}))
        return 1
    action_poll = max(1.0, float(getattr(args, "action_poll", 2.0)))
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    with (STATE_DIR / "identity_dashboard_watch.lock").open("a+") as lock:
        try:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print(json.dumps({"ok": False, "error": "dashboard_watcher_already_running"}))
            return 1
        args._bridge_active = True
        try:
            last_sync = 0.0
            while True:
                now = time.time()
                if last_sync == 0.0 or (now - last_sync) >= args.interval:
                    cmd_sync_dashboard(args)
                    sys.stdout.flush()
                    last_sync = time.time()
                time.sleep(min(action_poll, args.interval))
                try:
                    handled, refresh = poll_and_process_panel_actions(args.session)
                except RuntimeError:
                    handled, refresh = (0, False)
                if handled and refresh and (time.time() - last_sync) >= 15.0:
                    cmd_sync_dashboard(args)
                    sys.stdout.flush()
                    last_sync = time.time()
        except KeyboardInterrupt:
            return 0


def cmd_eject(args: argparse.Namespace) -> int:
    ab_eval(
        "(() => { window.__ZED_FLEET_PANEL__?.destroy?.(); location.reload(); return 'reloading'; })()",
        session=args.session, use_stdin=True, timeout=30, retries=0,
    )
    print(json.dumps({"ok": True, "action": "reloading_native_gemini_ui"}))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Single-Tab Gemini Fleet Control Panel injector & CLI")
    p.add_argument("--session", default=BROWSER_SESSION, help="agent-browser session attached to gemini.google.com")
    sub = p.add_subparsers(dest="cmd", required=True)

    pi = sub.add_parser("inject", help="Unwire Gemini UI and mount the Fleet Control Panel")
    pi.add_argument("--seed", action="store_true")
    pi.add_argument("--refresh-resources", action="store_true")
    pi.add_argument("--no-refresh-statuses", action="store_true", help="Skip live backend status scan of all tracked workers on install")
    pi.add_argument("--target-url", default="")
    pi.add_argument("--restore-tab", action="store_true")
    pi.add_argument("--wait-secs", type=float, default=5.0)
    pi.set_defaults(func=cmd_inject)

    ps = sub.add_parser("status", help="Read live state from the mounted Fleet Control Panel")
    ps.set_defaults(func=cmd_status)

    pd = sub.add_parser("seed", help="Push local tracked session roster into an already-mounted panel")
    pd.set_defaults(func=cmd_seed)

    pr = sub.add_parser("sync-resources", help="Push fresh pi/agy/Colab resource telemetry into the mounted panel")
    pr.add_argument("--refresh", action="store_true")
    pr.set_defaults(func=cmd_sync_resources)

    pb = sub.add_parser("sync-dashboard", help="Sync identity-bound accounts and workers to the mounted panel")
    pb.add_argument("--refresh-resources", action="store_true")
    pb.set_defaults(func=cmd_sync_dashboard)

    pw = sub.add_parser("watch-dashboard", help="Refresh the identity-bound dashboard and handle UI actions until interrupted")
    pw.add_argument("--interval", type=float, default=120.0, help="Seconds between refreshes (minimum 60)")
    pw.add_argument("--action-poll", type=float, default=2.0, help="Seconds between local UI action bridge checks")
    pw.add_argument("--refresh-resources", action="store_true")
    pw.set_defaults(func=cmd_watch_dashboard)

    pa = sub.add_parser("process-actions", help="Drain and execute queued dashboard UI actions once")
    pa.add_argument("--sync-if-needed", action="store_true")
    pa.add_argument("--refresh-resources", action="store_true")
    pa.set_defaults(func=cmd_process_actions)

    pe = sub.add_parser("eject", help="Destroy the panel and reload native Gemini Web UI")
    pe.set_defaults(func=cmd_eject)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return int(args.func(args))
