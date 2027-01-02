"""Inspect and explicitly confirm one identity-bound Consumer approval card."""
from __future__ import annotations

import json
import re
from typing import Any

from .config import DEFAULT_EFFORT, DEFAULT_MODEL
from .identities import scoped_eval
from .js_snippets import GQL_HELPER_JS

CARD_HELPER_JS = r'''
  function findApprovalCard(root) {
    const pending = [root], seen = new WeakSet();
    while (pending.length) {
      const obj = pending.pop();
      if (!obj || typeof obj !== 'object' || seen.has(obj)) continue;
      seen.add(obj);
      if (obj.remyConfirmationCard && typeof obj.remyConfirmationCard === 'object') return obj.remyConfirmationCard;
      for (const value of Object.values(obj)) if (value && typeof value === 'object') pending.push(value);
    }
    return null;
  }
  async function describeApprovalCard(card) {
    if (!card || typeof card !== 'object') return null;
    const header = typeof card.headerText === 'string' ? card.headerText : '';
    const body = typeof card.bodyText === 'string' ? card.bodyText : '';
    if ((!header && !body) || header.length > 8000 || body.length > 8000) return null;
    const lists = [card.groupedPrimaryActions, card.primaryButtons, card.groupedSecondaryActions, card.secondaryButtons];
    const actions = lists.flatMap(x => Array.isArray(x) ? x : []).map(a => ({
      label: typeof a?.labelText === 'string' ? a.labelText : '',
      query: typeof a?.action?.userQuery === 'string' ? a.action.userQuery : null,
    }));
    if (!actions.length || actions.length > 30 || actions.some(a => a.label.length > 1000 || (a.query && a.query.length > 8000))) return null;
    const encoded = new TextEncoder().encode(JSON.stringify(card));
    if (encoded.length > 262144) return null;
    const digest = await crypto.subtle.digest('SHA-256', encoded);
    return {header, body, actions, fingerprint:Array.from(new Uint8Array(digest), x => x.toString(16).padStart(2,'0')).join('')};
  }
'''


def _expression(task_id: str, *, fingerprint: str | None = None, action_index: int | None = None,
                model: str = DEFAULT_MODEL, effort: str = DEFAULT_EFFORT) -> str:
    tail = "return {ok:true, card:description};"
    if fingerprint is not None:
        tail = f'''
  if (description.fingerprint !== {json.dumps(fingerprint)}) return {{ok:false,submitted:false,error:'approval_card_changed'}};
  const action = description.actions[{int(action_index)}];
  if (!action || !action.query) return {{ok:false,submitted:false,error:'approval_action_unavailable'}};
  const oldId = node?.currentTurnIdentifiers?.requestId || null;
  if (!oldId) return {{ok:false,submitted:false,error:'approval_turn_identity_unknown'}};
  const send = await gqlSendTaskTurn({{acct:fleetAccountIndex,convId:cid,text:action.query,
    model:{json.dumps(model)},effort:{json.dumps(effort)},isConfirmation:true,attachments:[],forceFreshXsrf:true}});
  if (!send?.ok) return {{ok:false,submitted:true,error:'approval_outcome_unknown'}};
  let newId = send.reqId || null;
  if (!newId || newId === oldId) {{
    try {{
      const after = await gqlExecuteQuery(fleetAccountIndex,'SavedConversationPageQuery',{{conversationId:'c_'+cid}},true);
      newId = after?.body?.data?.viewer?.conversationTurns?.edges?.[0]?.node?.currentTurnIdentifiers?.requestId || null;
    }} catch (_) {{}}
  }}
  if (!newId || newId === oldId) return {{ok:false,submitted:true,error:'approval_outcome_unknown'}};
  return {{ok:true,submitted:true,respId:newId}};'''
    return f'''(async () => {{
{GQL_HELPER_JS}
{CARD_HELPER_JS}
  const cid = {json.dumps(task_id)};
  const query = await gqlExecuteQuery(fleetAccountIndex,'SavedConversationPageQuery',{{conversationId:'c_'+cid}},true);
  if (!query?.ok) return {{ok:false,submitted:false,error:'approval_card_query_failed'}};
  const node = query?.body?.data?.viewer?.conversationTurns?.edges?.[0]?.node;
  const description = await describeApprovalCard(findApprovalCard(node?.response));
  if (!description) return {{ok:false,submitted:false,error:'approval_card_unavailable'}};
  {tail}
}})()'''


def inspect_consumer_approval(target: dict[str, Any]) -> dict[str, Any]:
    if target.get("surface") != "consumer" or not target.get("accountKey") or not target.get("convId"):
        return {"ok": False, "error": "consumer_identity_bound_worker_required"}
    try:
        result = scoped_eval(str(target["accountKey"]), _expression(str(target["convId"])), timeout=45)
    except RuntimeError as exc:
        return {"ok": False, "error": str(exc)}
    if not isinstance(result, dict):
        return {"ok": False, "error": "invalid_approval_card_response"}
    return {**result, "name": target.get("name"), "acct": target.get("acct")}


def confirm_consumer_approval(target: dict[str, Any], fingerprint: str | None, action_index: int | None,
                              *, model: str = DEFAULT_MODEL, effort: str = DEFAULT_EFFORT) -> dict[str, Any]:
    """Submit only an explicitly selected action from the unchanged reviewed card, once."""
    from .account_dispatch import _begin_followup, _mark_creation
    base = {"name": target.get("name"), "acct": target.get("acct"), "convId": target.get("convId")}
    if target.get("surface") != "consumer" or not target.get("accountKey") or not target.get("convId"):
        return {**base, "ok": False, "error": "consumer_identity_bound_worker_required"}
    if not isinstance(fingerprint, str) or not re.fullmatch(r"[0-9a-f]{64}", fingerprint) or type(action_index) is not int or action_index < 0:
        return {**base, "ok": False, "error": "approval_requires_card_fingerprint_and_action"}
    try:
        operation = _begin_followup(target, target.get("project"), kind="approval")
    except (KeyError, RuntimeError, ValueError) as exc:
        return {**base, "ok": False, "error": str(exc)}
    try:
        result = scoped_eval(str(target["accountKey"]), _expression(str(target["convId"]), fingerprint=fingerprint,
                             action_index=action_index, model=model, effort=effort), timeout=90)
    except RuntimeError:
        _mark_creation(operation, "unknown", error="approval_outcome_unknown")
        return {**base, "ok": False, "operationId": operation, "error": "approval_outcome_unknown"}
    if not isinstance(result, dict) or (result.get("submitted") is not False and not (result.get("ok") is True and result.get("submitted") is True and result.get("respId"))):
        _mark_creation(operation, "unknown", error="approval_outcome_unknown")
        return {**base, "ok": False, "operationId": operation, "error": "approval_outcome_unknown"}
    if result.get("submitted") is False:
        error = str(result.get("error") or "approval_not_sent")
        _mark_creation(operation, "failed", error=error)
        return {**base, "ok": False, "error": error}
    _mark_creation(operation, "completed", task_id=str(target["convId"]))
    out = {**base, "ok": True, "respId": result.get("respId"), "operationId": operation}
    try:
        from .account_tasks import _record_identity_event
        out["historyEvent"] = _record_identity_event(target, "approve", "Confirmed reviewed Consumer approval")
    except Exception:
        out["historyError"] = "history_write_failed"
    return out
