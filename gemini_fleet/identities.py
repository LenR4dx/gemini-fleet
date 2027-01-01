"""Discover stable, locally salted account identities in existing browser targets.

The registry stores no email, organization identifier, cookie, or target URL.
Discovery is read-only with respect to remote accounts and does not select tabs.
"""

from __future__ import annotations

import json
import secrets
import subprocess
from typing import Any
from urllib.parse import urlsplit

from .browser import assert_session_daemon_alive
from .config import BROWSER_SESSION, REPO_ROOT, STATE_DIR, FileLock, atomic_write_json, read_json

IDENTITIES_FILE = STATE_DIR / "account_identities.json"
IDENTITY_SCRIPT = REPO_ROOT / "scripts" / "cdp-identities.js"
SCOPED_EVAL_SCRIPT = REPO_ROOT / "scripts" / "cdp-scoped-eval.js"


def _attached_cdp_url(session: str) -> str:
    assert_session_daemon_alive(session)
    run = subprocess.run(["agent-browser", "--session", session, "--json", "get", "cdp-url"],
                         capture_output=True, text=True, timeout=15, check=True)
    try:
        data = json.loads(run.stdout)
        url = data["data"]["cdpUrl"]
        parsed = urlsplit(url)
        if data.get("success") is not True or parsed.scheme not in ("ws", "wss") or not parsed.hostname or parsed.username is not None:
            raise ValueError("invalid endpoint")
    except (KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise RuntimeError("CDP endpoint unavailable") from None
    return url


def _valid_target(target: Any) -> bool:
    return (isinstance(target, dict) and isinstance(target.get("identity"), str)
            and len(target["identity"]) == 64 and all(c in "0123456789abcdef" for c in target["identity"])
            and target.get("surface") in ("consumer", "enterprise")
            and type(target.get("index")) is int and target["index"] >= 0
            and isinstance(target.get("targetId"), str) and bool(target["targetId"]))


def collect_targets(salt: str, *, session: str = BROWSER_SESSION) -> list[dict[str, Any]]:
    """Return ephemeral target IDs and salted identity digests for authenticated tabs."""
    url = _attached_cdp_url(session)
    try:
        result = subprocess.run(["node", str(IDENTITY_SCRIPT)], input=json.dumps({"cdpUrl": url, "salt": salt}),
                                capture_output=True, text=True, timeout=75, check=True)
        data = json.loads(result.stdout)
        targets = data["targets"]
        if data.get("ok") is not True or not isinstance(targets, list) or not all(_valid_target(t) for t in targets):
            raise ValueError("invalid target data")
    except (OSError, subprocess.SubprocessError, KeyError, TypeError, ValueError, json.JSONDecodeError):
        raise RuntimeError("Account discovery failed") from None
    return targets


def refresh_identity_inventory(*, session: str = BROWSER_SESSION, include_targets: bool = False) -> dict[str, Any]:
    """Enroll discovered stable identities; keep old identities when their tabs disappear."""
    with FileLock(IDENTITIES_FILE.with_suffix(".lock")):
        old = read_json(IDENTITIES_FILE, None)
        if old is None:
            if IDENTITIES_FILE.exists():
                raise RuntimeError("Invalid local identity registry; refusing to replace it")
            old = {"version": 1, "salt": secrets.token_hex(32), "accounts": {}}
        if (not isinstance(old, dict) or old.get("version") != 1
                or not isinstance(old.get("accounts"), dict)
                or not isinstance(old.get("salt"), str) or len(old["salt"]) != 64
                or any(c not in "0123456789abcdef" for c in old["salt"])):
            raise RuntimeError("Invalid local identity registry; refusing to replace it")
        for key, entry in old["accounts"].items():
            if (not isinstance(key, str) or len(key) != 64 or any(c not in "0123456789abcdef" for c in key)
                    or not isinstance(entry, dict) or entry.get("surface") not in ("consumer", "enterprise")):
                raise RuntimeError("Invalid local identity registry; refusing to replace it")
        targets = collect_targets(old["salt"], session=session)
        accounts = old["accounts"]
        for item in accounts.values():
            if isinstance(item, dict):
                item["visible"] = False
        for target in targets:
            key = target["identity"]
            existing = accounts.get(key)
            if existing is not None and (not isinstance(existing, dict) or existing.get("surface") != target["surface"]):
                raise RuntimeError("Identity registry conflict")
            if existing is None:
                existing = {"surface": target["surface"], "fleetSlot": target["index"]}
                accounts[key] = existing
            elif "fleetSlot" not in existing:
                previous = existing.get("indexes") or []
                existing["fleetSlot"] = previous[0] if len(previous) == 1 else None
            existing["visible"] = True
            existing.setdefault("indexes", [])
        for key, entry in accounts.items():
            observed = sorted({t["index"] for t in targets if t["identity"] == key})
            if observed:
                entry["indexes"] = observed
        atomic_write_json(IDENTITIES_FILE, old)
        result = {"ok": True, "accounts": [
            {"accountKey": key, "surface": item["surface"], "fleetSlot": item.get("fleetSlot"), "indexes": item.get("indexes", []),
             "status": "DISCOVERED" if item.get("visible") else "UNKNOWN"}
            for key, item in sorted(accounts.items())
        ]}
        if include_targets:
            result["_targets"] = targets
        return result


def resolve_account_target(account_key: str, targets: list[dict[str, Any]]) -> dict[str, Any]:
    """Resolve only by stable identity; never fall back to a mutable account index."""
    matches = [t for t in targets if _valid_target(t) and t["identity"] == account_key]
    if not matches:
        raise RuntimeError("account_target_unavailable")
    if len({(t["surface"], t["index"]) for t in matches}) != 1:
        raise RuntimeError("account_target_ambiguous")
    return sorted(matches, key=lambda t: t["targetId"])[0]


def identity_target_snapshot(*, session: str = BROWSER_SESSION) -> list[dict[str, Any]]:
    registry = read_json(IDENTITIES_FILE, None)
    salt = registry.get("salt") if isinstance(registry, dict) else None
    if not isinstance(salt, str) or len(salt) != 64 or any(c not in "0123456789abcdef" for c in salt):
        raise RuntimeError("identity_registry_unavailable")
    return collect_targets(salt, session=session)


def scoped_eval(account_key: str, expression: str, *, session: str = BROWSER_SESSION, timeout: int = 60,
                targets: list[dict[str, Any]] | None = None) -> Any:
    """Evaluate an expression on the current tab for an enrolled identity.

    The page verifies identity immediately before the expression runs. Expressions may
    use ``fleetAccountIndex`` to access the account's current, potentially changed index.
    No automatic retry is performed after an ambiguous failure.
    """
    registry = read_json(IDENTITIES_FILE, None)
    if not isinstance(registry, dict) or registry.get("version") != 1 or not isinstance(registry.get("accounts"), dict):
        raise RuntimeError("identity_registry_unavailable")
    salt = registry.get("salt")
    entry = registry["accounts"].get(account_key)
    if (not isinstance(salt, str) or len(salt) != 64 or any(c not in "0123456789abcdef" for c in salt)
            or not isinstance(entry, dict) or entry.get("surface") not in ("consumer", "enterprise")):
        raise RuntimeError("account_identity_unavailable")
    target = resolve_account_target(account_key, targets if targets is not None else collect_targets(salt, session=session))
    if target["surface"] != entry["surface"]:
        raise RuntimeError("account_identity_mismatch")
    payload = {"cdpUrl": _attached_cdp_url(session), "salt": salt, "targetId": target["targetId"],
               "identity": account_key, "surface": entry["surface"], "expression": expression,
               "timeoutMs": max(1000, min(120000, int(timeout * 1000)))}
    try:
        result = subprocess.run(["node", str(SCOPED_EVAL_SCRIPT)], input=json.dumps(payload),
                                capture_output=True, text=True, timeout=min(135, timeout + 15), check=True)
        data = json.loads(result.stdout)
    except (OSError, subprocess.SubprocessError, ValueError, json.JSONDecodeError):
        raise RuntimeError("scoped_evaluation_outcome_unknown") from None
    if not isinstance(data, dict) or data.get("ok") is not True or "value" not in data:
        error = str(data.get("error") or "scoped_evaluation_outcome_unknown") if isinstance(data, dict) else "scoped_evaluation_outcome_unknown"
        allowed = {"account_target_unavailable", "account_identity_mismatch", "evaluation_timeout", "target_connection_failed", "evaluation_failed", "unserializable_result"}
        raise RuntimeError(error if error in allowed else "scoped_evaluation_outcome_unknown")
    value = data["value"]
    if isinstance(value, str) and value.startswith(("{", "[")):
        try:
            return json.loads(value)
        except json.JSONDecodeError:
            pass
    return value
