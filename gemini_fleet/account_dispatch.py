"""Identity-bound worker creation with durable, fail-closed reservations."""

from __future__ import annotations

import json
import time
import uuid
from typing import Any

from .account_tasks import account_for_slot
from .backend.backoff import MAX_ORIGIN_PROMPT_CHARS
from .backend.state import archive_turn_into_history, assert_project_ownership, load_sessions_raw, load_state, make_action_history_entry, merge_worker_history, save_sessions_raw, save_state, slot_has_active_lease
from .config import DEFAULT_EFFORT, DEFAULT_MODEL, STATE_DIR, atomic_write_json, ensure_project_header, extract_project_from_text, read_json, sanitize_project_name, state_lock
from .enterprise import _JS_PATH
from .identities import refresh_identity_inventory, scoped_eval
from .js_snippets import GQL_HELPER_JS
from .surfaces import state_key

PENDING_CREATIONS_FILE = STATE_DIR / "pending_account_creations.json"


def _read_pending() -> list[dict[str, Any]]:
    data = read_json(PENDING_CREATIONS_FILE, None)
    if data is None and not PENDING_CREATIONS_FILE.exists():
        return []
    if not isinstance(data, dict) or not isinstance(data.get("operations"), list) or not all(isinstance(x, dict) for x in data["operations"]):
        raise RuntimeError("creation_journal_invalid")
    return data["operations"]


def list_pending_creations() -> list[dict[str, Any]]:
    """List unresolved operations without exposing prompts or automatically retrying."""
    with state_lock():
        return [dict(op) for op in _read_pending() if op.get("status") in ("in_flight", "unknown")]


def reconcile_pending_creations(
    *,
    resolve_operation_id: str | None = None,
    attach_task_id: str | None = None,
    mark_failed: bool = False,
) -> dict[str, Any]:
    """Inspect or explicitly reconcile unresolved identity-bound operations.

    Never auto-attaches or auto-retries. Inspection returns candidate remote tasks
    not currently tracked locally so a human or orchestrator can decide explicitly.
    """
    from .account_tasks import identity_list_convs

    if resolve_operation_id is None:
        pending = list_pending_creations()
        if not pending:
            return {"ok": True, "pending": [], "count": 0, "requiresManualDecision": False}
        try:
            inventory = refresh_identity_inventory(include_targets=True)
            accounts_by_key = {a["accountKey"]: a for a in inventory.get("accounts", []) if a.get("status") == "DISCOVERED"}
            targets = inventory.get("_targets")
        except RuntimeError as exc:
            return {"ok": True, "pending": [{**op, "candidates": [], "inspectError": str(exc), "requiresManualDecision": True}
                                            for op in pending],
                    "count": len(pending), "requiresManualDecision": True}
        with state_lock():
            tracked_cids = {
                (str(e.get("accountKey") or ""), str(e.get("convId") or ""))
                for e in load_sessions_raw()
                if e.get("convId")
            }
        cache: dict[str, list[dict[str, Any]] | str] = {}
        enriched: list[dict[str, Any]] = []
        for op in pending:
            key = str(op.get("accountKey") or "")
            if key not in accounts_by_key:
                enriched.append({**op, "candidates": [], "inspectError": "account_target_unavailable", "requiresManualDecision": True})
                continue
            if key not in cache:
                try:
                    listed = identity_list_convs(accounts_by_key[key], limit=25, targets=targets)
                    cache[key] = list(listed.get("convs") or []) if listed.get("ok") else str(listed.get("error") or "list_failed")
                except RuntimeError as exc:
                    cache[key] = str(exc)
            entry = cache[key]
            if isinstance(entry, str):
                enriched.append({**op, "candidates": [], "inspectError": entry, "requiresManualDecision": True})
                continue
            candidates = [
                c for c in entry
                if isinstance(c, dict) and c.get("convId") and (key, str(c["convId"])) not in tracked_cids
            ]
            enriched.append({**op, "candidates": candidates[:10], "requiresManualDecision": True})
        return {"ok": True, "pending": enriched, "count": len(enriched), "requiresManualDecision": True}

    if bool(attach_task_id) == bool(mark_failed):
        return {"ok": False, "error": "choose_either_attach_or_mark_failed"}

    with state_lock():
        operations = _read_pending()
        op = next((o for o in operations if o.get("operationId") == resolve_operation_id), None)
        if op is None:
            return {"ok": False, "error": "operation_not_found"}
        if op.get("status") not in ("in_flight", "unknown"):
            return {"ok": False, "error": "operation_already_resolved", "status": op.get("status")}
        op_copy = dict(op)

    if mark_failed:
        with state_lock():
            operations = _read_pending()
            op = next((o for o in operations if o.get("operationId") == resolve_operation_id), None)
            if op is None or op.get("status") not in ("in_flight", "unknown"):
                return {"ok": False, "error": "operation_state_changed"}
            op["status"] = "reconciled_failed"
            op["updatedTs"] = int(time.time())
            entries = load_sessions_raw()
            for e in entries:
                if e.get("pendingOperation") == resolve_operation_id:
                    e.pop("pendingOperation", None)
                    e.pop("reservedUntilTs", None)
                    e.pop("reservedProject", None)
                    e.pop("leaseToken", None)
            save_sessions_raw(entries)
            atomic_write_json(PENDING_CREATIONS_FILE, {"version": 1, "operations": operations})
        return {"ok": True, "operationId": resolve_operation_id, "status": "reconciled_failed", "name": op_copy.get("name")}

    # Explicit attach mode: confirm task exists remotely on the SAME accountKey before attaching!
    task_id = str(attach_task_id or "").strip()
    key = str(op_copy.get("accountKey") or "")
    try:
        inventory = refresh_identity_inventory(include_targets=True)
        account = next((a for a in inventory.get("accounts", []) if a.get("accountKey") == key and a.get("status") == "DISCOVERED"), None)
        if account is None:
            return {"ok": False, "error": "account_target_unavailable"}
        listed = identity_list_convs(account, limit=50, targets=inventory.get("_targets"))
        if not listed.get("ok"):
            return {"ok": False, "error": str(listed.get("error") or "remote_verification_failed")}
        found = next((c for c in listed.get("convs") or [] if str(c.get("convId") or "") == task_id), None)
        if found is None:
            return {"ok": False, "error": "task_not_found_on_bound_account"}
    except RuntimeError as exc:
        return {"ok": False, "error": str(exc)}

    _register_created(
        account,
        str(op_copy.get("name") or f"u{account['fleetSlot']}_{task_id[:6]}"),
        task_id,
        str(found.get("agentId") or ""),
        str(found.get("title") or "Reconciled task"),
        DEFAULT_MODEL,
        DEFAULT_EFFORT,
        op_copy.get("project"),
        None,
        operation_id=resolve_operation_id,
    )
    _mark_creation(resolve_operation_id, "reconciled_attached", task_id=task_id)
    return {"ok": True, "operationId": resolve_operation_id, "status": "reconciled_attached",
            "name": op_copy.get("name"), "acct": account.get("fleetSlot"), "convId": task_id}


def _begin_creation(account: dict[str, Any], name: str, project: str | None, lease_token: str | None = None) -> str:
    """Persist a reservation before sending; unknown outcomes never expire automatically."""
    with state_lock():
        operations = _read_pending()
        key, slot = account["accountKey"], int(account["fleetSlot"])
        if any(op.get("accountKey") == key and op.get("name") == name and op.get("status") in ("in_flight", "unknown") for op in operations):
            raise RuntimeError("creation_reconciliation_required")
        entries = load_sessions_raw()
        entry = next((e for e in entries if int(e["acct"]) == slot and e["name"] == name), None)
        if entry and (entry.get("convId") or entry.get("pendingOperation") or
                      (slot_has_active_lease(entry) and (not lease_token or entry.get("leaseToken") != lease_token))):
            raise RuntimeError("worker_name_in_use")
        if entry and entry.get("accountKey") not in (None, key):
            raise RuntimeError("worker_identity_conflict")
        operation_id = uuid.uuid4().hex
        if entry is None:
            entry = {"acct": slot, "name": name, "convId": None, "project": None}
            entries.append(entry)
        entry.update({"surface": account["surface"], "accountKey": key, "pendingOperation": operation_id})
        save_sessions_raw(entries)
        operations.append({"operationId": operation_id, "accountKey": key, "acct": slot,
                           "surface": account["surface"], "name": name, "project": project,
                           "status": "in_flight", "startedTs": int(time.time())})
        atomic_write_json(PENDING_CREATIONS_FILE, {"version": 1, "operations": operations})
        return operation_id


def _mark_creation(operation_id: str, status: str, *, task_id: str | None = None, error: str | None = None) -> None:
    with state_lock():
        operations = _read_pending()
        operation = next((op for op in operations if op.get("operationId") == operation_id), None)
        if operation is None:
            raise RuntimeError("creation_journal_missing")
        operation["status"] = status
        operation["updatedTs"] = int(time.time())
        if task_id:
            operation["taskId"] = str(task_id)
        if error:
            operation["error"] = error
        if status == "failed":
            entries = load_sessions_raw()
            for entry in entries:
                if entry.get("pendingOperation") == operation_id:
                    entry.pop("pendingOperation", None)
                    entry.pop("reservedUntilTs", None)
                    entry.pop("reservedProject", None)
                    entry.pop("leaseToken", None)
            save_sessions_raw(entries)
        atomic_write_json(PENDING_CREATIONS_FILE, {"version": 1, "operations": operations})


def _begin_followup(target: dict[str, Any], project: str | None, *, kind: str = "followup") -> str:
    with state_lock():
        operations = _read_pending()
        slot, name, key, cid = int(target["acct"]), str(target["name"]), target.get("accountKey"), str(target.get("convId") or "")
        current = next((e for e in load_sessions_raw() if int(e["acct"]) == slot and e["name"] == name), None)
        if not key or not cid or not current or current.get("accountKey") != key or str(current.get("convId") or "") != cid:
            raise RuntimeError("worker_identity_or_state_changed")
        if any(op.get("accountKey") == key and op.get("name") == name and op.get("status") in ("in_flight", "unknown") for op in operations):
            raise RuntimeError("creation_reconciliation_required")
        operation_id = uuid.uuid4().hex
        operations.append({"operationId": operation_id, "accountKey": key, "acct": slot, "surface": target.get("surface"),
                           "name": name, "project": project, "parentTaskId": cid, "kind": kind,
                           "status": "in_flight", "startedTs": int(time.time())})
        atomic_write_json(PENDING_CREATIONS_FILE, {"version": 1, "operations": operations})
        return operation_id


def _register_followup(target: dict[str, Any], successor_id: str, agent_id: str,
                       text: str, response_id: str | None, project: str | None) -> None:
    slot, name, key = int(target["acct"]), str(target["name"]), str(target["accountKey"])
    surface, parent = str(target["surface"]), str(target["convId"])
    now = int(time.time())
    event = make_action_history_entry("prompt", "Sent follow-up prompt", actor="cli", detail=text[:300])
    with state_lock():
        entries = load_sessions_raw()
        current = next((e for e in entries if int(e["acct"]) == slot and e["name"] == name), None)
        if not current or current.get("accountKey") != key or str(current.get("convId") or "") != parent:
            raise RuntimeError("worker_identity_or_state_changed")
        state = load_state()
        convs = state.setdefault("convs", {})
        old_key = state_key(slot, parent, surface)
        prev = convs.get(old_key) if isinstance(convs.get(old_key), dict) else {}
        next_rec = dict(prev)
        next_rec.update({"name": name, "acct": slot, "surface": surface, "accountKey": key,
                         "convId": successor_id, "project": project, "respId": response_id,
                         "promptHead": text[:200], "candState": [1], "kind": "LIVE", "lastStep": "QUEUED",
                         "stepCount": 0, "steps": [], "respFull": "", "respTail": "", "dlUrls": [], "zipNames": [],
                         "lastChangeTs": now, "lastPollTs": now})
        current["project"] = project
        if surface == "enterprise":
            next_rec["parentTaskId"] = parent
            next_rec["agentId"] = agent_id
            current["convId"] = successor_id
            if agent_id:
                current["agentId"] = agent_id
        next_rec["history"] = merge_worker_history(archive_turn_into_history(prev), [event])
        convs[state_key(slot, successor_id, surface)] = next_rec
        save_sessions_raw(entries)
        save_state(state)


def _register_created(account: dict[str, Any], name: str, task_id: str, agent_id: str,
                      prompt: str, model: str, effort: str, project: str | None, response_id: str | None,
                      operation_id: str | None = None) -> None:
    slot, surface, key = int(account["fleetSlot"]), account["surface"], account["accountKey"]
    event = make_action_history_entry("new_worker", f"Started worker ({model} · {effort})", actor="cli", detail=prompt[:300])
    now = int(time.time())
    with state_lock():
        entries = load_sessions_raw()
        match = next((e for e in entries if int(e["acct"]) == slot and e["name"] == name), None)
        if match is not None and (match.get("convId") or (slot_has_active_lease(match) and match.get("pendingOperation") != operation_id)):
            raise RuntimeError("worker_registration_conflict")
        if match is not None and match.get("accountKey") not in (None, key):
            raise RuntimeError("worker_identity_conflict")
        if match is None:
            match = {"acct": slot, "name": name}
            entries.append(match)
        match.update({"convId": task_id, "project": project, "surface": surface, "accountKey": key})
        for field in ("pendingOperation", "reservedUntilTs", "reservedProject", "leaseToken"):
            match.pop(field, None)
        if agent_id:
            match["agentId"] = agent_id
        save_sessions_raw(entries)
        state = load_state()
        record = {
            "name": name, "acct": slot, "convId": task_id, "project": project,
            "surface": surface, "accountKey": key, "respId": response_id,
            "promptHead": prompt[:200], "candState": [1], "stepCount": 0, "lastStep": "QUEUED",
            "steps": [], "lastChangeTs": now, "firstSeenTs": now, "lastPollTs": now,
            "errStreak": 0, "kind": "LIVE", "history": [event],
            "originSpec": {"text": prompt[:MAX_ORIGIN_PROMPT_CHARS], "attachments": [], "model": model,
                           "effort": effort, "project": project, "failedAccts": [], "reruns": 0},
        }
        if agent_id:
            record["agentId"] = agent_id
        state.setdefault("convs", {})[state_key(slot, task_id, surface)] = record
        save_state(state)


def identity_new_worker(slot: int, prompt: str, *, name: str | None = None, model: str | None = None,
                        effort: str | None = None, project: str | None = None,
                        approval: str | None = None, attachments: list[str] | None = None,
                        register: bool = True, force: bool = False, lease_token: str | None = None) -> dict[str, Any]:
    """Create once on the selected stable identity; quarantine ambiguous outcomes."""
    if not str(prompt or "").strip():
        raise ValueError("empty_prompt")
    if not register:
        raise RuntimeError("identity_bound_registration_required")
    _ = force  # Cannot override an active name or an ambiguous prior creation.
    project = sanitize_project_name(project) or extract_project_from_text(prompt)
    prompt = ensure_project_header(prompt, project)
    inventory = refresh_identity_inventory(include_targets=True)
    account = account_for_slot(inventory["accounts"], int(slot))
    if attachments and account["surface"] != "consumer":
        raise RuntimeError("ENTERPRISE_UPLOAD_UNSUPPORTED")
    worker_name = name or f"u{int(slot)}_{uuid.uuid4().hex[:10]}"
    use_model, use_effort = model or DEFAULT_MODEL, effort or DEFAULT_EFFORT
    from .scheduler import get_active_cooldowns, record_cooldown
    active_cds = get_active_cooldowns()
    if account["accountKey"] in active_cds or f"slot:{int(slot)}" in active_cds:
        cd = active_cds.get(account["accountKey"]) or active_cds.get(f"slot:{int(slot)}") or {}
        return {"ok": False, "name": worker_name, "acct": int(slot), "surface": account["surface"],
                "error": "cooldown_active", "remainingSecs": cd.get("remainingSecs")}
    operation_id = _begin_creation(account, worker_name, project, lease_token)
    submission_started = False
    try:
        if account["surface"] == "consumer":
            from .backend.dispatch import reserve_webui_launch_slot
            from .account_upload import identity_upload_attachment
            reserve_webui_launch_slot(acct=int(slot), label=f"new-worker:u/{int(slot)}:{worker_name}")
            uploaded = [identity_upload_attachment(account["accountKey"], path, targets=inventory.get("_targets"))
                        for path in (attachments or [])]
            expression = f'''(async () => {{
{GQL_HELPER_JS}
  const send = await gqlSendTaskTurn({{acct: fleetAccountIndex, convId: null, text: {json.dumps(prompt)},
    model: {json.dumps(use_model)}, effort: {json.dumps(use_effort)}, isConfirmation: false, attachments: {json.dumps(uploaded)}, forceFreshXsrf: true}});
  let verify = null;
  if (send.ok && send.convId) {{
    try {{
      await new Promise(r => setTimeout(r, 2500));
      const q = await gqlExecuteQuery(fleetAccountIndex, 'SavedConversationPageQuery', {{conversationId: 'c_' + send.convId}}, true);
      const t = q?.body?.data?.viewer?.conversationTurns?.edges?.[0]?.node, r = t?.response || {{}};
      verify = {{reqId: t?.currentTurnIdentifiers?.requestId || null, modelAttr: r.modelAttributionName || null,
        modeCategory: r.resolvedModeCategory || null, thinkingLevel: r.thinkingLevel || null, finalResponse: r.finalResponse}};
    }} catch (_) {{ verify = {{error: 'verification_unavailable'}}; }}
  }}
  return {{send, verify}};
}})()'''
        else:
            source = _JS_PATH.read_text(encoding="utf-8")
            options = {"prompt": prompt, "title": prompt[:80] or "Fleet task", "model": use_model,
                       "effort": use_effort, "approvalMode": approval or "ASK"}
            expression = "(async () => {\n" + source + "\nreturn await ZF_ENTERPRISE.createTask(" + json.dumps(options) + ");\n})()"
        submission_started = True
        result = scoped_eval(account["accountKey"], expression, timeout=90, targets=inventory.get("_targets"))
        send = result.get("send") if account["surface"] == "consumer" and isinstance(result, dict) else result
        verify = result.get("verify") if account["surface"] == "consumer" and isinstance(result, dict) else None
        task_id = str((send or {}).get("convId") or (send or {}).get("taskId") or "") if isinstance(send, dict) else ""
        if not isinstance(send, dict) or not send.get("ok") or not task_id:
            err_txt = str((send or {}).get("error") or (send or {}).get("blocked") or "") if isinstance(send, dict) else ""
            status_code = (send or {}).get("status") if isinstance(send, dict) else None
            if status_code == 429 or any(tok in err_txt.upper() for tok in ("HTTP_429", "QUOTA_EXHAUSTED", "CONCURRENCY_LIMIT_REACHED", "RESOURCE_EXHAUSTED")):
                record_cooldown(account["accountKey"], 180.0, err_txt or f"http_{status_code}",
                                retry_after=(send or {}).get("retryAfter") if isinstance(send, dict) else None)
            _mark_creation(operation_id, "unknown", error="creation_outcome_unconfirmed")
            return {"ok": False, "name": worker_name, "acct": int(slot), "surface": account["surface"],
                    "operationId": operation_id, "error": "creation_outcome_unconfirmed", "send": send}
        response_id = ((verify or {}).get("reqId") or send.get("reqId")) if isinstance(verify, dict) else send.get("reqId")
        _register_created(account, worker_name, task_id, str(send.get("agentId") or ""), prompt,
                          use_model, use_effort, project, response_id, operation_id)
        _mark_creation(operation_id, "completed", task_id=task_id)
        return {"ok": True, "name": worker_name, "acct": int(slot), "surface": account["surface"],
                "accountKey": account["accountKey"], "convId": task_id, "project": project,
                "agentId": send.get("agentId"), "send": send, "verify": verify,
                "effortVerified": bool(verify and verify.get("thinkingLevel") == send.get("requestedThinkingLevel"))}
    except Exception as exc:
        safe = {"account_target_unavailable", "account_target_ambiguous", "account_identity_mismatch",
                "identity_registry_unavailable", "account_identity_unavailable"}
        code = str(exc) if isinstance(exc, RuntimeError) and str(exc) in safe else ("attachment_or_preparation_failed" if not submission_started else "creation_outcome_unknown")
        _mark_creation(operation_id, "failed" if code in safe or not submission_started else "unknown", task_id=locals().get("task_id"), error=code)
        return {"ok": False, "name": worker_name, "acct": int(slot), "surface": account["surface"],
                "operationId": operation_id, "error": code}


def identity_followup(target: dict[str, Any], text: str, *, model: str | None = None, effort: str | None = None,
                      project: str | None = None, attachments: list[str] | None = None,
                      force: bool = False) -> dict[str, Any]:
    """Continue a bound worker exactly once, preserving the parent and its history."""
    from .account_tasks import identity_scan

    base = {"name": target.get("name"), "acct": target.get("acct"), "convId": target.get("convId"), "surface": target.get("surface")}
    if not target.get("accountKey") or target.get("surface") not in ("consumer", "enterprise") or not target.get("convId"):
        return {**base, "ok": False, "error": "account_identity_unbound"}
    if attachments and target.get("surface") != "consumer":
        return {**base, "ok": False, "error": "ENTERPRISE_UPLOAD_UNSUPPORTED"}
    if not str(text or "").strip():
        return {**base, "ok": False, "error": "empty_prompt"}
    project = sanitize_project_name(project) or sanitize_project_name(target.get("project"))
    try:
        assert_project_ownership(target, project, allow_claim_unnamed=True, force=force)
    except Exception as exc:
        return {**base, "ok": False, "error": str(exc)}
    before = identity_scan([target])[0]
    if before.get("err") or before.get("candState") not in ([1], [2]):
        return {**base, "ok": False, "error": "worker_state_unknown"}
    if before.get("candState") == [1]:
        return {**base, "ok": False, "error": "already_running_on_backend"}
    try:
        operation_id = _begin_followup(target, project)
    except RuntimeError as exc:
        return {**base, "ok": False, "error": str(exc)}
    use_model, use_effort = model or DEFAULT_MODEL, effort or DEFAULT_EFFORT
    parent, surface = str(target["convId"]), str(target["surface"])
    submission_started = False
    try:
        if surface == "consumer":
            from .account_upload import identity_upload_attachment
            from .identities import identity_target_snapshot
            upload_targets = identity_target_snapshot() if attachments else None
            uploaded = [identity_upload_attachment(str(target["accountKey"]), path, targets=upload_targets)
                        for path in (attachments or [])]
            expression = f'''(async () => {{
{GQL_HELPER_JS}
  const send = await gqlSendTaskTurn({{acct:fleetAccountIndex, convId:{json.dumps(parent)}, text:{json.dumps(text)},
    model:{json.dumps(use_model)}, effort:{json.dumps(use_effort)}, isConfirmation:false, attachments:{json.dumps(uploaded)}, forceFreshXsrf:true}});
  let verify = null;
  if (send.ok) {{
    try {{
      await new Promise(r => setTimeout(r, 2500));
      const q = await gqlExecuteQuery(fleetAccountIndex, 'SavedConversationPageQuery', {{conversationId:'c_' + {json.dumps(parent)}}}, true);
      const t = q?.body?.data?.viewer?.conversationTurns?.edges?.[0]?.node, r = t?.response || {{}};
      verify = {{reqId:t?.currentTurnIdentifiers?.requestId || null, thinkingLevel:r.thinkingLevel || null}};
    }} catch (_) {{ verify = {{error:'verification_unavailable'}}; }}
  }}
  return {{send, verify}};
}})()'''
        else:
            source = _JS_PATH.read_text(encoding="utf-8")
            options = {"prompt": text, "title": text[:80] or "Fleet follow-up", "model": use_model,
                       "effort": use_effort, "approvalMode": "ASK", "agentId": str(target.get("agentId") or ""),
                       "parentTaskId": parent}
            expression = "(async () => {\n" + source + "\nconst created = await ZF_ENTERPRISE.createTask(" + json.dumps(options) + ");\n" + \
                "if (!created.ok || !created.taskId) return {created};\n" + \
                "const check = await ZF_ENTERPRISE.getTask({taskId:created.taskId,agentId:created.agentId});\n" + \
                "return {created, contextVerified:!!(check.ok && check.task && check.task.parentTaskId === " + json.dumps(parent) + ")};\n})()"
        submission_started = True
        raw = scoped_eval(str(target["accountKey"]), expression, timeout=90)
        if not isinstance(raw, dict):
            _mark_creation(operation_id, "unknown", error="followup_outcome_unknown")
            return {**base, "ok": False, "operationId": operation_id, "error": "followup_outcome_unknown"}
        if surface == "consumer":
            send, verify = raw.get("send") or {}, raw.get("verify") or {}
            response_id = send.get("reqId") or verify.get("reqId")
            if not send.get("ok") or not response_id or response_id == before.get("respId"):
                _mark_creation(operation_id, "unknown", error="followup_outcome_unknown")
                return {**base, "ok": False, "operationId": operation_id, "error": "followup_outcome_unknown"}
            successor, agent_id = parent, ""
        else:
            created = raw.get("created") or {}
            successor, agent_id, response_id = str(created.get("taskId") or ""), str(created.get("agentId") or ""), None
            if not created.get("ok") or not successor or not raw.get("contextVerified"):
                _mark_creation(operation_id, "unknown", task_id=successor or None, error="followup_context_unverified")
                return {**base, "ok": False, "operationId": operation_id, "successorTaskId": successor or None,
                        "error": "followup_context_unverified", "contextVerified": False}
        _register_followup(target, successor, agent_id, text, response_id, project)
        _mark_creation(operation_id, "completed", task_id=successor)
        return {**base, "ok": True, "convId": successor, "parentTaskId": parent if surface == "enterprise" else None,
                "contextLinkVerified": True, "contextVerified": None, "respId": response_id}
    except Exception as exc:
        safe = {"account_target_unavailable", "account_target_ambiguous", "account_identity_mismatch",
                "identity_registry_unavailable", "account_identity_unavailable"}
        code = str(exc) if isinstance(exc, RuntimeError) and str(exc) in safe else ("attachment_or_preparation_failed" if not submission_started else "followup_outcome_unknown")
        _mark_creation(operation_id, "failed" if code in safe or not submission_started else "unknown", task_id=locals().get("successor"), error=code)
        return {**base, "ok": False, "operationId": operation_id, "error": code}
