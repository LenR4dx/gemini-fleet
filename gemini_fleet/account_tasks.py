"""Read task lists through a verified stable identity and its current browser target."""

from __future__ import annotations

from typing import Any

from .enterprise import _JS_PATH, _scrub
from .identities import refresh_identity_inventory, scoped_eval
from .js_snippets import ACCOUNT_CTX_HELPER_JS, GQL_HELPER_JS


def account_for_slot(accounts: list[dict[str, Any]], slot: int) -> dict[str, Any]:
    matches = [a for a in accounts if a.get("fleetSlot") == slot]
    if len(matches) != 1:
        raise RuntimeError("account_slot_ambiguous" if matches else "account_slot_unavailable")
    if matches[0].get("status") != "DISCOVERED":
        raise RuntimeError("account_target_unavailable")
    return matches[0]


def identity_list_convs(account: dict[str, Any], limit: int = 20) -> dict[str, Any]:
    limit = max(1, min(200, int(limit)))
    slot = account.get("fleetSlot")
    key = account["accountKey"]
    surface = account["surface"]
    if surface == "enterprise":
        source = _JS_PATH.read_text(encoding="utf-8")
        expression = "(async () => {\n" + source + f"\nreturn await ZF_ENTERPRISE.listTasks({{pageSize:{min(50, limit)},limit:{limit}}});\n}})()"
        raw = scoped_eval(key, expression, timeout=60)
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
      const g = await gqlExecuteQuery(acct, 'RecentConversationsListPaginationQuery', {{count: Math.min(50, lim - convs.length), cursor}});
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
  const r = await batchRpc(acct, 'MaZiqc', [lim, null, [0, null, 1]], `/u/${{acct}}/app`);
  const list = Array.isArray(r.parsed?.[2]) ? r.parsed[2] : [];
  const convs = list.map(c => ({{convId: String(c?.[0] || '').replace(/^c_/, ''), title: c?.[1] || '',
    tsSec: Array.isArray(c?.[5]) ? c[5][0] : null, lastCand: c?.[21] || null, isAgentChat: false}}));
  return {{ok: r.status === 200, status: r.status, source: 'MaZiqc', authuserIndex: acct, convs, count: convs.length}};
}})()'''
    raw = scoped_eval(key, expression, timeout=60)
    if not isinstance(raw, dict):
        return {"ok": False, "acct": slot, "surface": surface, "error": "invalid_task_response", "convs": []}
    return {**raw, "acct": slot, "surface": surface, "accountKey": key}


def list_slot_convs(slot: int, limit: int = 20) -> dict[str, Any]:
    try:
        account = account_for_slot(refresh_identity_inventory()["accounts"], int(slot))
        return identity_list_convs(account, limit)
    except RuntimeError as exc:
        return {"ok": False, "acct": int(slot), "error": str(exc), "convs": []}
