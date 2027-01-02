"""Read quota diagnostics independently through identity-bound browser targets."""

from __future__ import annotations

from typing import Any

from .enterprise import _JS_PATH, _drop_public, _scrub
from .identities import refresh_identity_inventory, scoped_eval
from .js_snippets import GQL_HELPER_JS

# This is a read-only query. A missing/changed signature is reported as unknown.
_CONSUMER_QUOTA = r'''(async () => {
  const vars = JSON.stringify({includeUsageLimits: true, g1Request: {}, workspaceRequest: {}});
  let sig = '2/yV6ogJH305BmDAuEcd/qMMe5cm2NO9iZW2ahPv/ynt0=';
  try { sig = sessionStorage.getItem('__zedUsageQsig_v1') || sig; } catch (_) {}
  const qs = new URLSearchParams({query_signature: sig, variables: vars});
  const response = await fetch(`/u/${fleetAccountIndex}/_/BardChatUi/graphql/schemas/GEMINI_WEB_GRAPHQL/executeQuery?${qs}`, {
    method: 'GET', credentials: 'same-origin', redirect: 'manual', headers: {Accept: 'application/json'},
    signal: AbortSignal.timeout(12000),
  });
  if (response.type === 'opaqueredirect') return {ok: false, error: 'redirect', status: response.status};
  if (!response.ok) return {ok: false, error: 'usage_request_failed', status: response.status};
  let parsed;
  try { parsed = JSON.parse(await response.text()); } catch (_) { return {ok: false, error: 'invalid_usage_response'}; }
  const viewer = (Array.isArray(parsed) ? parsed[0] : parsed)?.data?.viewer;
  const usage = viewer?.if_can_see_usage_limits?.rpcs?.getUsageInfo;
  if (!viewer || !usage) return {ok: false, error: 'usage_unknown'};
  const attrs = viewer.status?.accountAttributes || {};
  let models = [], modelsVerified = false, capabilities = {attachments: true};
  try {
''' + GQL_HELPER_JS + r'''
    const boot = await gqlExecuteQuery(fleetAccountIndex, 'ChatLayoutSurfaceBootstrapQuery', {}, true);
    const st = boot?.body?.data?.viewer?.status || {};
    const configs = Array.isArray(st?.geminiModePolicy?.configs) ? st.geminiModePolicy.configs : [];
    if (configs.length) {
      models = configs.map(c => ({
        title: String(c?.modeConfig?.title || ''),
        modeCategory: String(c?.modeConfig?.modeCategory || ''),
        disabled: !!c?.modeConfig?.isDisabled,
        hasUpsell: !!c?.modeConfig?.upsellConfig,
        thinkingLevels: Array.isArray(c?.thinkingLevelConfigs)
          ? c.thinkingLevelConfigs.map(t => ({level: String(t?.thinkingLevel || ''), disabled: !!t?.isDisabled, hasUpsell: !!t?.upsellConfig}))
          : [],
      })).filter(m => m.title || m.modeCategory);
      modelsVerified = models.length > 0;
    }
    const fg = st?.featureGates || {};
    capabilities = {
      attachments: true,
      agentMode: !!fg.canAccessRemy,
      drive: !!fg.canAccessDrive,
      workspaceExtensions: !!fg.canUseWorkspaceExtensions,
      codeUpload: !!(fg.canAccessCodeRepositoryUpload || fg.canAccessCodeFolderUpload),
      deepResearch: !!fg.canSeeDeepResearchInToolMenu,
      artifacts: false,
    };
  } catch (_) {}
  return {ok: true, acct: fleetAccountIndex, subscriptionTier: usage.subscriptionTier || null,
    isDasherAccount: !!attrs.isDasherAccount, isTier1ConsumerAccount: !!attrs.isTier1ConsumerAccount,
    isTier2ConsumerAccount: !!attrs.isTier2ConsumerAccount, isTierNeonConsumerAccount: !!attrs.isTierNeonConsumerAccount,
    pools: Array.isArray(usage.pools) ? usage.pools : [],
    models, modelsVerified, capabilities};
})()'''


def identity_quotas(account_keys: list[str] | None = None) -> list[dict[str, Any]]:
    """Query selected identities independently, keeping unknowns explicit."""
    inventory = refresh_identity_inventory(include_targets=True)
    requested = set(account_keys or [])
    accounts = inventory["accounts"]
    known = {item["accountKey"] for item in accounts}
    results: list[dict[str, Any]] = [
        {"accountKey": key, "ok": False, "error": "account_identity_unavailable"}
        for key in sorted(requested - known)
    ]
    enterprise_source = _JS_PATH.read_text(encoding="utf-8")
    enterprise_expr = "(async () => {\n" + enterprise_source + "\nreturn await ZF_ENTERPRISE.quotaReport();\n})()"
    for account in accounts:
        key = account["accountKey"]
        if requested and key not in requested:
            continue
        row = {"accountKey": key, "surface": account["surface"], "indexes": account["indexes"],
               "acct": account.get("fleetSlot")}
        if account["status"] != "DISCOVERED":
            results.append({**row, "ok": False, "error": "account_target_unavailable"})
            continue
        try:
            data = scoped_eval(key, enterprise_expr if account["surface"] == "enterprise" else _CONSUMER_QUOTA,
                               timeout=90, targets=inventory.get("_targets"))
        except RuntimeError as exc:
            results.append({**row, "ok": False, "error": str(exc)})
            continue
        if not isinstance(data, dict):
            results.append({**row, "ok": False, "error": "invalid_quota_response"})
            continue
        clean = _drop_public(_scrub(data))
        if account["surface"] == "consumer":
            clean["authuserIndex"] = clean.get("acct")
            clean.setdefault("capabilities", {"attachments": True})
        if account["surface"] == "enterprise":
            clean["historicalReasons"] = clean.pop("reasons", [])
            clean["remainingQuota"] = None
            clean["quotaStatus"] = "UNKNOWN"
            clean["capabilities"] = {"attachments": False, "artifacts": True, "streamResult": True}
        results.append({**clean, **row})
    return results


def identity_capabilities(account_keys: list[str] | None = None) -> list[dict[str, Any]]:
    """Return redacted verified models, quotas, capabilities, and Enterprise connectors."""
    rows = identity_quotas(account_keys)
    enterprise_source = _JS_PATH.read_text(encoding="utf-8")
    ent_conn_expr = "(async () => {\n" + enterprise_source + "\nreturn await ZF_ENTERPRISE.listConnectors();\n})()"
    out: list[dict[str, Any]] = []
    for row in rows:
        item = dict(row)
        if item.get("surface") == "enterprise" and item.get("ok") and item.get("accountKey"):
            try:
                conns = scoped_eval(str(item["accountKey"]), ent_conn_expr, timeout=30)
            except RuntimeError:
                conns = None
            if isinstance(conns, dict) and conns.get("ok"):
                items = _scrub(conns.get("connectors") or [])
                highlights = {
                    str(c.get("connectorConfigId") or c.get("displayName")): {
                        "displayName": c.get("displayName"),
                        "authorizationState": c.get("authorizationState"),
                        "notRequiredReason": c.get("notRequiredReason"),
                    }
                    for c in items
                    if isinstance(c, dict) and any(k in str(c.get("displayName") or "").lower() for k in ("drive", "github", "gitlab", "google docs", "google sheets"))
                }
                item["connectors"] = {"count": int(conns.get("count") or len(items)), "highlights": highlights}
        out.append(item)
    return out


def select_slot_quotas(rows: list[dict[str, Any]], slots: list[int] | None) -> list[dict[str, Any]]:
    """Select by the locally bound slot, never by a reordered authuser index."""
    if not slots:
        return rows
    selected = []
    for slot in slots:
        matches = [row for row in rows if row.get("acct") == slot]
        if len(matches) == 1:
            selected.append(matches[0])
        else:
            selected.append({"acct": slot, "ok": False,
                             "error": "account_slot_ambiguous" if matches else "account_slot_unavailable"})
    return selected
