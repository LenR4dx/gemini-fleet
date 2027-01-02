"""Idempotent, identity-verified local action bridge for the Fleet Control Panel."""

from __future__ import annotations

import re
import time
from typing import Any

from ..config import STATE_DIR, atomic_write_json, read_json, sanitize_project_name, state_lock
from ..enterprise import _scrub

PROCESSED_UI_ACTIONS_FILE = STATE_DIR / "processed_ui_actions.json"
_ACTION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")
_MUTATING_TYPES = {
    "NEW_WORKER",
    "FOLLOWUP_PROMPT",
    "ABORT_WORKER",
    "RELEASE_WORKER",
    "CONFIRM_APPROVAL",
    "DOWNLOAD_ARTIFACT",
    "RECONCILE_CLEAR",
}
_MAX_LEDGER_ENTRIES = 500


def _load_ledger() -> dict[str, Any]:
    raw = read_json(PROCESSED_UI_ACTIONS_FILE, None)
    if isinstance(raw, dict) and isinstance(raw.get("actions"), dict):
        return raw
    return {"version": 1, "actions": {}}


def _save_ledger(ledger: dict[str, Any]) -> None:
    actions = ledger.get("actions") or {}
    if len(actions) > _MAX_LEDGER_ENTRIES:
        ordered = sorted(actions.items(), key=lambda kv: float((kv[1] or {}).get("ts") or 0.0))
        ledger["actions"] = dict(ordered[-_MAX_LEDGER_ENTRIES:])
    atomic_write_json(PROCESSED_UI_ACTIONS_FILE, ledger)


def _resolve_bound_target(action: dict[str, Any]) -> tuple[dict[str, Any] | None, str | None]:
    """Resolve a tracked worker and fail closed if ``accountKey`` does not match."""
    from ..backend.state import load_sessions_raw, load_state
    from ..surfaces import state_key

    want_key = str(action.get("accountKey") or "").strip()
    want_conv = str(action.get("convId") or "").strip()
    want_name = str(action.get("name") or "").strip()
    if not re.fullmatch(r"[0-9a-f]{64}", want_key):
        return (None, "account_identity_unbound")
    if not want_conv and not want_name:
        return (None, "missing_worker_target")

    entries = load_sessions_raw()
    matches = [
        e for e in entries
        if isinstance(e, dict)
        and e.get("accountKey") == want_key
        and ((want_conv and str(e.get("convId") or "") == want_conv)
             or (not want_conv and want_name and str(e.get("name") or "") == want_name))
    ]
    if len(matches) != 1:
        return (None, "worker_identity_mismatch_or_unavailable")
    entry = dict(matches[0])
    if want_name and str(entry.get("name") or "") != want_name:
        return (None, "worker_identity_mismatch_or_unavailable")
    if want_conv and str(entry.get("convId") or "") != want_conv:
        return (None, "worker_identity_mismatch_or_unavailable")
    if not entry.get("convId"):
        return (None, "worker_not_active")

    # Enrich with latest state record fields (e.g. agentId).
    surface = str(entry.get("surface") or "consumer")
    st = load_state().get("convs", {}).get(state_key(int(entry["acct"]), str(entry["convId"]), surface), {})
    if isinstance(st, dict) and st.get("agentId") and not entry.get("agentId"):
        entry["agentId"] = str(st["agentId"])
    return (entry, None)


def _run_action_impl(action: dict[str, Any]) -> dict[str, Any]:
    atype = str(action.get("type") or "").upper()
    if atype == "REFRESH_NOW":
        return {"ok": True, "type": atype, "refreshRequested": True}

    if atype == "NEW_WORKER":
        from ..account_dispatch import identity_new_worker
        from ..identities import refresh_identity_inventory

        want_key = str(action.get("accountKey") or "").strip()
        if not re.fullmatch(r"[0-9a-f]{64}", want_key):
            return {"ok": False, "type": atype, "error": "account_identity_unbound"}
        inv = refresh_identity_inventory()
        acct_row = next((a for a in inv.get("accounts", []) if a.get("accountKey") == want_key), None)
        if not acct_row or acct_row.get("status") != "DISCOVERED" or acct_row.get("fleetSlot") is None:
            return {"ok": False, "type": atype, "error": "account_target_unavailable"}
        prompt = str(action.get("prompt") or "")
        if not prompt.strip():
            return {"ok": False, "type": atype, "error": "empty_prompt"}
        res = identity_new_worker(
            int(acct_row["fleetSlot"]),
            prompt,
            name=str(action.get("name") or "").strip() or None,
            model=str(action.get("model") or "").strip() or None,
            effort=str(action.get("effort") or "high").strip() or "high",
            project=str(action.get("project") or "").strip() or None,
            approval=str(action.get("approval") or "ASK").strip().upper() if acct_row.get("surface") == "enterprise" else None,
        )
        return {"type": atype, **_scrub(res)}

    if atype == "RECONCILE_INSPECT":
        from ..account_dispatch import reconcile_pending_creations

        return {"type": atype, **_scrub(reconcile_pending_creations())}

    if atype == "RECONCILE_CLEAR":
        from ..account_dispatch import reconcile_pending_creations

        op_id = str(action.get("operationId") or "").strip()
        if not op_id:
            return {"ok": False, "type": atype, "error": "missing_operation_id"}
        return {"type": atype, **_scrub(reconcile_pending_creations(resolve_operation_id=op_id, mark_failed=True))}

    target, err = _resolve_bound_target(action)
    if err or target is None:
        return {"ok": False, "type": atype, "error": err or "worker_identity_mismatch_or_unavailable"}

    if atype == "FETCH_RESULT":
        from ..account_tasks import identity_result

        row = identity_result(target)
        return {"type": atype, "ok": not row.get("err"), "worker": target.get("name"), "convId": target.get("convId"),
                "acct": target.get("acct"), "surface": target.get("surface"), **_scrub(row)}

    if atype == "FOLLOWUP_PROMPT":
        from ..account_dispatch import identity_followup

        prompt = str(action.get("prompt") or "")
        if not prompt.strip():
            return {"ok": False, "type": atype, "error": "empty_prompt"}
        res = identity_followup(
            target,
            prompt,
            model=str(action.get("model") or "").strip() or None,
            effort=str(action.get("effort") or "").strip() or None,
            project=target.get("project"),
        )
        return {"type": atype, **_scrub(res)}

    if atype == "ABORT_WORKER":
        from ..account_tasks import identity_abort

        return {"type": atype, **_scrub(identity_abort(target))}

    if atype == "RELEASE_WORKER":
        from ..account_tasks import identity_release

        res = identity_release([target], project=target.get("project"), delete_remote=True)[0]
        return {"type": atype, **_scrub(res)}

    if atype == "INSPECT_APPROVAL_CARD":
        from ..account_approval import inspect_consumer_approval

        res = inspect_consumer_approval(target)
        return {"type": atype, "worker": target.get("name"), "convId": target.get("convId"),
                "acct": target.get("acct"), **_scrub(res)}

    if atype == "CONFIRM_APPROVAL":
        from ..account_tasks import identity_approve

        fp = action.get("fingerprint")
        idx = action.get("actionIndex")
        res = identity_approve(
            target,
            actor="cli",
            fingerprint=str(fp) if fp is not None else None,
            action_index=int(idx) if isinstance(idx, int) and not isinstance(idx, bool) else None,
            model=str(action.get("model") or "").strip() or None,
            effort=str(action.get("effort") or "").strip() or None,
        )
        return {"type": atype, **_scrub(res)}

    if atype == "DOWNLOAD_ARTIFACT":
        from ..account_tasks import identity_download

        proj = sanitize_project_name(target.get("project")) or "unnamed"
        dest_dir = str(STATE_DIR / "downloads" / proj)
        res = identity_download(target, dest_dir, artifact_path=str(action.get("artifactPath") or "").strip() or None)
        return {"type": atype, **_scrub(res)}

    return {"ok": False, "type": atype, "error": "unsupported_ui_action"}


def execute_ui_action(action: dict[str, Any]) -> dict[str, Any]:
    """Execute one dashboard UI action idempotently, failing closed on duplicate or bad IDs."""
    if not isinstance(action, dict):
        return {"ok": False, "error": "invalid_ui_action"}
    action_id = str(action.get("actionId") or "").strip()
    atype = str(action.get("type") or "").upper()
    if not _ACTION_ID_RE.fullmatch(action_id):
        return {"ok": False, "type": atype, "error": "invalid_action_id"}

    is_mutating = atype in _MUTATING_TYPES
    with state_lock():
        ledger = _load_ledger()
        existing = ledger["actions"].get(action_id)
        if isinstance(existing, dict) and existing.get("status") in ("in_flight", "done"):
            cached = dict(existing.get("result") or {"ok": False, "error": "action_already_recorded"})
            cached["actionId"] = action_id
            cached["deduplicated"] = True
            return cached
        if is_mutating:
            ledger["actions"][action_id] = {
                "type": atype,
                "status": "in_flight",
                "ts": time.time(),
                "result": {"ok": False, "error": "action_in_flight"},
            }
            _save_ledger(ledger)

    try:
        result = _run_action_impl(action)
    except Exception as exc:
        result = {"ok": False, "type": atype, "error": _scrub(f"{type(exc).__name__}: {exc}")}
    if not isinstance(result, dict):
        result = {"ok": False, "type": atype, "error": "invalid_action_result"}
    result["actionId"] = action_id

    if is_mutating:
        with state_lock():
            ledger = _load_ledger()
            ledger["actions"][action_id] = {
                "type": atype,
                "status": "done",
                "ts": time.time(),
                "result": result,
            }
            _save_ledger(ledger)
    return result
