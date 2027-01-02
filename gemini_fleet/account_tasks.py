"""Read task lists through a verified stable identity and its current browser target."""

from __future__ import annotations

import json
import base64
import os
import re
import subprocess
import time
import urllib.parse
from typing import Any

from .enterprise import _JS_PATH, _scrub
from .identities import refresh_identity_inventory, scoped_eval
from .js_snippets import ACCOUNT_CTX_HELPER_JS, GQL_HELPER_JS


def _record_identity_event(target: dict[str, Any], action: str, summary: str) -> dict[str, Any] | None:
    from .backend.state import load_state, make_action_history_entry, merge_worker_history, save_state
    from .config import state_lock
    from .surfaces import state_key

    event = make_action_history_entry(action, summary, actor="cli")
    with state_lock():
        state = load_state()
        key = state_key(int(target["acct"]), str(target["convId"]), str(target.get("surface") or "consumer"))
        record = state.get("convs", {}).get(key)
        if not isinstance(record, dict) or record.get("accountKey") != target.get("accountKey"):
            return None
        record["history"] = merge_worker_history(record.get("history") or [], [event])
        save_state(state)
    return event


def account_for_slot(accounts: list[dict[str, Any]], slot: int) -> dict[str, Any]:
    matches = [a for a in accounts if a.get("fleetSlot") == slot]
    if len(matches) != 1:
        raise RuntimeError("account_slot_ambiguous" if matches else "account_slot_unavailable")
    if matches[0].get("status") != "DISCOVERED":
        raise RuntimeError("account_target_unavailable")
    return matches[0]


def identity_list_convs(account: dict[str, Any], limit: int = 20, *, targets: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    limit = max(1, min(200, int(limit)))
    slot = account.get("fleetSlot")
    key = account["accountKey"]
    surface = account["surface"]
    if surface == "enterprise":
        source = _JS_PATH.read_text(encoding="utf-8")
        expression = "(async () => {\n" + source + f"\nreturn await ZF_ENTERPRISE.listTasks({{pageSize:{min(50, limit)},limit:{limit}}});\n}})()"
        raw = scoped_eval(key, expression, timeout=60, targets=targets)
        if not isinstance(raw, dict):
            return {"ok": False, "acct": slot, "surface": surface, "error": "invalid_task_response", "convs": []}
        tasks = _scrub(raw.get("tasks") or [])
        convs = [{"convId": str(task.get("id") or ""), "title": str(task.get("title") or ""),
                  "state": str(task.get("state") or ""), "reason": str(task.get("reason") or ""),
                  "agentId": str(task.get("agentId") or "")} for task in tasks if isinstance(task, dict)]
        return {"ok": bool(raw.get("ok")), "acct": slot, "surface": surface,
                "source": "widgetListTasks", "convs": convs, "count": len(convs), "error": raw.get("error")}
    if surface != "consumer":
        raise RuntimeError("account_surface_unknown")
    expression = f'''(async () => {{
{ACCOUNT_CTX_HELPER_JS}
{GQL_HELPER_JS}
  const acct = fleetAccountIndex, lim = {limit};
  try {{
    let cursor = null;
    const convs = [];
    let valid = true;
    for (let page = 0; page < 4 && convs.length < lim; page++) {{
      const g = await gqlExecuteQuery(acct, 'RecentConversationsListPaginationQuery', {{count: Math.min(50, lim - convs.length), cursor}}, true);
      const conn = g?.body?.data?.viewer?.conversations;
      if (!g?.ok || !Array.isArray(conn?.edges)) {{ valid = false; break; }}
      for (const edge of conn.edges) {{
        const n = edge?.node || {{}};
        convs.push({{convId: String(n.conversationId || '').replace(/^c_/, ''), title: n.title || '',
          timestamp: n.timestamp || null, conversationType: n.conversationType || null,
          isAgentChat: !!n.isAgentChat, conversationState: n.conversationState || null, pinned: !!n.pinned}});
      }}
      if (!conn.pageInfo?.hasNextPage || !conn.pageInfo?.endCursor) break;
      cursor = conn.pageInfo.endCursor;
    }}
    if (valid) return {{ok: true, source: 'graphql', authuserIndex: acct, convs, count: convs.length}};
  }} catch (e) {{
    if (/SORRY_REDIRECT|HTTP_429|HTTP_503/.test(String(e))) throw e;
  }}
  const r = await batchRpc(acct, 'MaZiqc', [lim, null, [0, null, 1]], `/u/${{acct}}/app`, {{forceFresh:true}});
  const list = Array.isArray(r.parsed?.[2]) ? r.parsed[2] : [];
  const convs = list.map(c => ({{convId: String(c?.[0] || '').replace(/^c_/, ''), title: c?.[1] || '',
    tsSec: Array.isArray(c?.[5]) ? c[5][0] : null, lastCand: c?.[21] || null, isAgentChat: false}}));
  return {{ok: r.status === 200, status: r.status, source: 'MaZiqc', authuserIndex: acct, convs, count: convs.length}};
}})()'''
    raw = scoped_eval(key, expression, timeout=60, targets=targets)
    if not isinstance(raw, dict):
        return {"ok": False, "acct": slot, "surface": surface, "error": "invalid_task_response", "convs": []}
    return {**raw, "acct": slot, "surface": surface, "accountKey": key}


def list_slot_convs(slot: int, limit: int = 20) -> dict[str, Any]:
    try:
        inventory = refresh_identity_inventory(include_targets=True)
        account = account_for_slot(inventory["accounts"], int(slot))
        return identity_list_convs(account, limit, targets=inventory.get("_targets"))
    except RuntimeError as exc:
        return {"ok": False, "acct": int(slot), "error": str(exc), "convs": []}


def identity_scan(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Poll identity-bound workers; consumer responses are returned in full."""
    from .identities import identity_target_snapshot

    rows = []
    targets = None
    bound = [item for item in items if item.get("accountKey") and item.get("convId")]
    if len(bound) > 1:
        try:
            targets = identity_target_snapshot()
        except RuntimeError as exc:
            return [{**{k: item.get(k) for k in ("name", "acct", "convId", "project", "surface", "accountKey")},
                     "status": 0, "err": str(exc)} for item in items]
    for item in items:
        base = {k: item.get(k) for k in ("name", "acct", "convId", "project", "surface", "accountKey")}
        key, task_id, surface = item.get("accountKey"), str(item.get("convId") or ""), item.get("surface")
        if not key or not task_id or surface not in ("consumer", "enterprise"):
            rows.append({**base, "status": 0, "err": "account_identity_unbound"})
            continue
        if surface == "enterprise":
            source = _JS_PATH.read_text(encoding="utf-8")
            options = json.dumps({"taskId": task_id, "agentId": str(item.get("agentId") or "")})
            expression = "(async () => {\n" + source + "\nreturn await ZF_ENTERPRISE.getTask(" + options + ");\n})()"
        else:
            expression = f'''(async () => {{
{ACCOUNT_CTX_HELPER_JS}
  const acct = fleetAccountIndex, cid = {json.dumps(task_id)};
  const r = await batchRpc(acct, 'hNvQHb', [`c_${{cid}}`, 1, null, 1, [0], [4], null, 1], `/u/${{acct}}/app/${{cid}}`, {{forceFresh:true}});
  const t = r.parsed?.[0]?.[0];
  if (!t) return {{status:r.status, err:r.err || 'no_turn'}};
  const cand = t?.[3]?.[0]?.[0], text = cand?.[1]?.[0] || '';
  const rawSteps = Array.isArray(cand?.[37]?.[1]) ? cand[37][1] : [];
  const steps = rawSteps.map((s, i) => ({{idx:i+1, title:String(s?.[6] || s?.[0]?.[0] || '').trim()}}));
  const rawTurn = JSON.stringify(t), rawResp = JSON.stringify(t?.[3] ?? '');
  const dlUrls = [...new Set(rawResp.match(/https:\\/\\/contribution\\.usercontent\\.google\\.com\\/download[^"\\\\]+/g) || [])]
    .map(u => u.replace(/\\\\u003d/g, '=').replace(/\\\\u0026/g, '&'));
  const zipNames = [...new Set(rawResp.match(/[A-Za-z0-9._-]+\\.zip/g) || [])].filter(z => !z.startsWith('u003d'));
  return {{status:r.status, promptHead:String(t?.[2]?.[0]?.[0] || '').slice(0,160),
    respId:t?.[0]?.[1] || null, candId:cand?.[0] || null, candState:cand?.[8] || null,
    tsSec:Array.isArray(t?.[4]) ? t[4][0] : null, respLen:text.length, stepCount:steps.length,
    lastStep:steps.length ? steps[steps.length-1].title.slice(0,120) : '', steps,
    respTail:text.slice(-500).replace(/\\s+/g,' '), respFull:text, dlUrls, zipNames:zipNames.slice(0,6),
    hasApprovalCard:/remyConfirmationCard|action_card_content|hand\\s+off\\s+tasks\\s+to\\s+gemini|are\\s+you\\s+sure\\s+you\\s+want\\s+to\\s+proceed/i.test(rawTurn),
    isFailedTurn:/responseFailed|something\\s+went\\s+wrong|try\\s+again\\s+later|resource\\s+has\\s+been\\s+exhausted/i.test(rawTurn)}};
}})()'''
        try:
            raw = scoped_eval(str(key), expression, timeout=60, targets=targets)
        except RuntimeError as exc:
            rows.append({**base, "status": 0, "err": str(exc)})
            continue
        if not isinstance(raw, dict):
            rows.append({**base, "status": 0, "err": "invalid_task_response"})
            continue
        if surface == "enterprise":
            mapped = raw.get("mapped") if isinstance(raw.get("mapped"), dict) else {}
            rows.append({**base, "status": 200 if raw.get("ok") else int(raw.get("status") or 0),
                         "err": None if raw.get("ok") else str(raw.get("error") or "scan_failed"),
                         "agentId": str(mapped.get("agentId") or item.get("agentId") or ""),
                         "promptHead": str(mapped.get("promptHead") or ""), "respId": mapped.get("respId"),
                         "candState": mapped.get("candState"), "respLen": 0, "stepCount": mapped.get("stepCount") or 0,
                         "lastStep": mapped.get("lastStep") or "", "steps": [], "respTail": "", "respFull": "",
                         "dlUrls": [], "zipNames": [], "hasApprovalCard": bool(mapped.get("hasApprovalCard")),
                         "isFailedTurn": mapped.get("state") == "FAILED", "state": mapped.get("state"),
                         "reason": mapped.get("reason"), "resultStatus": "UNKNOWN"})
        else:
            rows.append({**base, **raw})
    return rows


def identity_result(target: dict[str, Any]) -> dict[str, Any]:
    """Fetch the full Consumer response or the Enterprise rendered response on demand."""
    from . import identities
    from .config import BROWSER_SESSION, REPO_ROOT, read_json
    from .surfaces import ENTERPRISE_ORIGINS

    row = identity_scan([target])[0]
    if target.get("surface") != "enterprise" or row.get("err"):
        return row
    if row.get("candState") == [1]:
        return {**row, "resultStatus": "WORKING"}
    key, task_id = target.get("accountKey"), str(target.get("convId") or "")
    registry = read_json(identities.IDENTITIES_FILE, None)
    if (not isinstance(registry, dict) or not isinstance(registry.get("accounts"), dict)
            or not isinstance(registry["accounts"].get(key), dict) or not task_id.isdigit()):
        return {**row, "err": "identity_registry_unavailable"}
    try:
        loc = scoped_eval(str(key), r'''({origin:location.origin, cid:(location.pathname.match(/\/cid\/([0-9a-f-]+)/i)||[])[1], index:fleetAccountIndex})''', timeout=30)
        if (not isinstance(loc, dict) or loc.get("origin") not in ENTERPRISE_ORIGINS
                or not re.fullmatch(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}", str(loc.get("cid") or ""))
                or type(loc.get("index")) is not int or loc["index"] < 0):
            return {**row, "err": "account_target_unavailable"}
        task_url = f"{loc['origin']}/u/{loc['index']}/cid/{loc['cid']}/sessions/{task_id}"
        req = {"cdpUrl": identities._attached_cdp_url(BROWSER_SESSION), "salt": registry.get("salt"),
               "identity": key, "taskUrl": task_url, "taskId": task_id}
        process = subprocess.run(["node", str(REPO_ROOT / "scripts" / "cdp-task-view.js")],
                                 input=json.dumps(req), capture_output=True, text=True, timeout=65, check=True)
        result = json.loads(process.stdout)
    except (OSError, RuntimeError, subprocess.SubprocessError, ValueError, json.JSONDecodeError):
        return {**row, "err": "enterprise_result_unavailable"}
    if not isinstance(result, dict) or not result.get("ok") or not isinstance(result.get("text"), str):
        return {**row, "err": "enterprise_result_unavailable"}
    text = result["text"]
    return {**row, "respFull": text, "respTail": text[-500:].replace("\n", " "), "respLen": len(text),
            "resultStatus": "AVAILABLE_UNVERIFIED", "resultSource": "enterprise_rendered_task",
            "completeness": "UNKNOWN"}


def identity_abort(target: dict[str, Any], resp_id: str | None = None, *, verify: bool = True) -> dict[str, Any]:
    """Cancel an existing task only on the account recorded with that task."""
    key, cid, surface = target.get("accountKey"), str(target.get("convId") or ""), target.get("surface")
    base = {"name": target.get("name"), "acct": target.get("acct"), "convId": cid, "surface": surface}
    if not key or not cid or surface not in ("consumer", "enterprise"):
        return {**base, "ok": False, "error": "account_identity_unbound"}
    if surface == "consumer":
        if not resp_id:
            scan = identity_scan([target])[0]
            resp_id = scan.get("respId")
            if not resp_id:
                return {**base, "ok": False, "error": "missing_resp_id"}
        expression = f'''(async () => {{
{ACCOUNT_CTX_HELPER_JS}
  const acct = fleetAccountIndex, cid = {json.dumps(cid)};
  const r = await batchRpc(acct, 'NkpXw', [[`c_${{cid}}`, {json.dumps(resp_id)}], [""]],
    `/u/${{acct}}/app/${{cid}}`, {{forceFresh:true, retryAuth:false}});
  return {{ok:r.status === 200, status:r.status, respId:{json.dumps(resp_id)}}};
}})()'''
    else:
        source = _JS_PATH.read_text(encoding="utf-8")
        opts = json.dumps({"taskId": cid, "agentId": str(target.get("agentId") or "")})
        expression = "(async () => {\n" + source + "\nreturn await ZF_ENTERPRISE.cancelTask(" + opts + ");\n})()"
    try:
        raw = scoped_eval(str(key), expression, timeout=45)
    except RuntimeError as exc:
        return {**base, "ok": False, "error": str(exc)}
    if not isinstance(raw, dict):
        return {**base, "ok": False, "error": "invalid_cancel_response"}
    result = {**_scrub(raw), **base}
    if result.get("ok"):
        result["cancelStatus"] = "REQUESTED"
        try:
            result["historyEvent"] = _record_identity_event(target, "manual_abort", "Requested worker cancellation")
        except Exception:
            result["historyError"] = "history_write_failed"
    if result.get("ok") and verify:
        after = identity_scan([target])[0]
        result["after"] = after
        if after.get("state") == "CANCELLED":
            result["cancelStatus"] = "CONFIRMED_CANCELLED"
        elif surface == "consumer" and not after.get("err") and after.get("candState") == [2]:
            result["cancelStatus"] = "CONFIRMED_STOPPED"
        else:
            result["cancelStatus"] = "UNKNOWN"
    return result


def identity_download(target: dict[str, Any], dest_dir: str, *, ack: bool = False) -> dict[str, Any]:
    """Download an artifact only from Google's expected host on the task's bound account."""
    key = target.get("accountKey")
    if not key or target.get("surface") != "consumer":
        return {"ok": False, "error": "identity_bound_download_unavailable"}
    scan = identity_scan([target])[0]
    if scan.get("err") or not scan.get("dlUrls"):
        return {"ok": False, "error": "no_download_url"}
    url = str(scan["dlUrls"][-1])
    try:
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme != "https" or parsed.hostname != "contribution.usercontent.google.com"
                or parsed.username is not None or parsed.password is not None or parsed.port not in (None, 443)
                or not (parsed.path == "/download" or parsed.path.startswith("/download/")) or parsed.fragment):
            raise ValueError("untrusted URL")
    except ValueError:
        return {"ok": False, "error": "untrusted_download_url"}
    expression = f'''(async () => {{
  const u = new URL({json.dumps(url)});
  if (u.origin !== 'https://contribution.usercontent.google.com' || !(u.pathname === '/download' || u.pathname.startsWith('/download/'))) return {{ok:false,error:'untrusted_download_url'}};
  u.searchParams.set('authuser', String(fleetAccountIndex));
  const r = await fetch(u.href, {{credentials:'include', redirect:'manual', signal:AbortSignal.timeout(90000)}});
  if (!r.ok || r.type === 'opaqueredirect') return {{ok:false,error:'download_failed',status:r.status}};
  const bytes = new Uint8Array(await r.arrayBuffer());
  let binary = '';
  for (let i = 0; i < bytes.length; i += 0x8000) binary += String.fromCharCode(...bytes.subarray(i, i + 0x8000));
  return {{ok:true, bytes:bytes.length, contentDisposition:r.headers.get('content-disposition') || '', data:btoa(binary)}};
}})()'''
    try:
        result = scoped_eval(str(key), expression, timeout=110)
    except RuntimeError as exc:
        return {"ok": False, "error": str(exc)}
    if not isinstance(result, dict) or not result.get("ok"):
        return {"ok": False, "error": (result or {}).get("error", "download_failed") if isinstance(result, dict) else "download_failed"}
    try:
        payload = base64.b64decode(result["data"], validate=True)
        if len(payload) != result.get("bytes"):
            raise ValueError("length mismatch")
        match = re.search(r'filename="?([^";]+)', str(result.get("contentDisposition") or ""))
        fallback = (scan.get("zipNames") or [f"{target.get('name') or 'artifact'}.zip"])[0]
        filename = os.path.basename(match.group(1) if match else fallback)
        if filename in ("", ".", "..") or any(ord(c) < 32 for c in filename):
            raise ValueError("invalid filename")
        os.makedirs(dest_dir, exist_ok=True)
        dest = os.path.join(dest_dir, filename)
        with open(dest, "xb") as out:
            out.write(payload)
    except (KeyError, ValueError, OSError) as exc:
        return {"ok": False, "error": "artifact_write_failed", "detail": type(exc).__name__}
    from .backend.state import mark_acked, record_conv_action
    event = record_conv_action(int(target["acct"]), str(target["convId"]), "downloaded",
                               f"Downloaded {filename} ({len(payload)} bytes)", actor="cli", name=str(target.get("name") or ""),
                               project=target.get("project"), meta={"file": filename, "bytes": len(payload)}, broadcast=False)
    if ack and scan.get("respId"):
        mark_acked(int(target["acct"]), str(target["convId"]), str(scan["respId"]), str(target.get("name") or ""))
    return {"ok": True, "name": target.get("name"), "acct": target.get("acct"), "dest": dest,
            "bytes": len(payload), "respId": scan.get("respId"), "historyEvent": event}


def identity_approve(target: dict[str, Any], *, actor: str = "cli", fingerprint: str | None = None,
                     action_index: int | None = None, model: str | None = None, effort: str | None = None) -> dict[str, Any]:
    base = {"name": target.get("name"), "acct": target.get("acct"), "convId": target.get("convId")}
    if actor != "cli":
        return {**base, "ok": False, "error": "approval_requires_explicit_action"}
    if not target.get("accountKey") or not target.get("convId"):
        return {**base, "ok": False, "error": "account_identity_unbound"}
    if target.get("surface") == "consumer":
        from .account_approval import confirm_consumer_approval
        from .config import DEFAULT_EFFORT, DEFAULT_MODEL
        return confirm_consumer_approval(target, fingerprint, action_index, model=model or DEFAULT_MODEL, effort=effort or DEFAULT_EFFORT)
    if target.get("surface") != "enterprise":
        return {**base, "ok": False, "error": "account_identity_unbound"}
    if fingerprint is not None or action_index is not None:
        return {**base, "ok": False, "error": "consumer_card_confirmation_requires_consumer"}
    source = _JS_PATH.read_text(encoding="utf-8")
    opts = json.dumps({"taskId": str(target["convId"]), "agentId": str(target.get("agentId") or "")})
    expression = "(async () => {\n" + source + "\nreturn await ZF_ENTERPRISE.resumeTask(" + opts + ");\n})()"
    try:
        result = scoped_eval(str(target["accountKey"]), expression, timeout=45)
    except RuntimeError as exc:
        return {**base, "ok": False, "error": str(exc)}
    if not isinstance(result, dict):
        return {**base, "ok": False, "error": "invalid_approval_response"}
    clean = {**_scrub(result), **base}
    if clean.get("ok"):
        try:
            clean["historyEvent"] = _record_identity_event(target, "approve", "Approved Enterprise action")
        except Exception:
            clean["historyError"] = "history_write_failed"
    return clean


def identity_release(targets: list[dict[str, Any]], *, project: str | None = None,
                     delete_remote: bool = True, force: bool = False) -> list[dict[str, Any]]:
    """Release local slots and report whether remote deletion actually succeeded."""
    from .backend.state import assert_project_ownership, load_sessions_raw, load_state, make_action_history_entry, merge_worker_history, save_sessions_raw, save_state
    from .config import state_lock
    from .surfaces import state_key

    results = []
    for target in targets:
        slot, name, cid = int(target["acct"]), str(target["name"]), str(target.get("convId") or "")
        base = {"acct": slot, "name": name, "oldConvId": cid}
        try:
            assert_project_ownership(target, project, allow_claim_unnamed=True, force=force)
        except Exception as exc:
            results.append({**base, "ok": False, "error": str(exc)})
            continue
        key, surface = target.get("accountKey"), target.get("surface")
        deleted: bool | None = None
        remote_error = None
        if delete_remote and cid:
            if not key or surface not in ("consumer", "enterprise"):
                results.append({**base, "ok": False, "error": "account_identity_unbound"})
                continue
            scan = identity_scan([target])[0]
            if scan.get("err"):
                results.append({**base, "ok": False, "error": "pre_release_scan_failed"})
                continue
            if scan.get("candState") not in ([1], [2]):
                results.append({**base, "ok": False, "error": "worker_state_unknown"})
                continue
            if scan.get("candState") == [1]:
                cancelled = identity_abort(target, resp_id=scan.get("respId"), verify=False)
                if not cancelled.get("ok"):
                    results.append({**base, "ok": False, "error": "cancel_before_release_failed"})
                    continue
                after_cancel = identity_scan([target])[0]
                if after_cancel.get("err") or after_cancel.get("candState") != [2]:
                    results.append({**base, "ok": False, "error": "cancellation_not_confirmed"})
                    continue
            if surface == "enterprise":
                source = _JS_PATH.read_text(encoding="utf-8")
                opts = json.dumps({"taskId": cid, "agentId": str(target.get("agentId") or "")})
                expression = "(async () => {\n" + source + "\nreturn await ZF_ENTERPRISE.deleteTask(" + opts + ");\n})()"
            else:
                expression = f'''(async () => {{
{GQL_HELPER_JS}
  const r = await gqlExecuteQuery(fleetAccountIndex, 'useDeleteConversationMutation',
    {{request:{{conversationId:'c_' + {json.dumps(cid)}}}}}, true, false);
  const present = !!r?.body?.data?.deleteConversation?._isPresent;
  return {{ok:!!(r?.ok && present), status:r?.status || 0}};
}})()'''
            try:
                remote = scoped_eval(str(key), expression, timeout=45)
            except RuntimeError as exc:
                results.append({**base, "ok": False, "error": "remote_delete_outcome_unknown", "detail": str(exc)})
                continue
            deleted = bool(isinstance(remote, dict) and remote.get("ok"))
            if not deleted:
                remote_error = str((remote or {}).get("error") or "remote_delete_failed") if isinstance(remote, dict) else "remote_delete_failed"
                status = (remote or {}).get("status") if isinstance(remote, dict) else None
                if "PERMISSION_DENIED" not in remote_error.upper() and status != 403:
                    results.append({**base, "ok": False, "error": remote_error, "remoteDeleted": None})
                    continue
        with state_lock():
            entries = load_sessions_raw()
            found = next((e for e in entries if int(e["acct"]) == slot and e["name"] == name and str(e.get("convId") or "") == cid), None)
            if found is None or (key and found.get("accountKey") != key):
                results.append({**base, "ok": False, "error": "worker_state_changed", "remoteDeleted": deleted})
                continue
            found["convId"] = None
            found["project"] = None
            save_sessions_raw(entries)
            state = load_state()
            record = state.get("convs", {}).get(state_key(slot, cid, str(surface or "consumer"))) if cid else None
            if isinstance(record, dict):
                record["kind"] = "RELEASED"
                record["releasedTs"] = int(time.time())
                record["remoteDeleted"] = deleted
                event = make_action_history_entry("release", "Released worker locally", actor="cli")
                record["history"] = merge_worker_history(record.get("history") or [], [event])
            save_state(state)
        results.append({**base, "ok": True, "localReleased": True, "remoteDeleted": deleted, "remoteError": remote_error})
    return results
