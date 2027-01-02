"""Gemini Enterprise widget backend.

The in-page client in ``panel/src/15_enterprise.js`` is the only implementation of
Discovery Engine widget RPCs. Python evaluates that file in the attached tab.
API keys, server tokens, cookies, and authorization headers stay in the page.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from .browser import ab_eval, broadcast_panel_sync, read_session_target
from .config import sanitize_project_name, state_lock
from .surfaces import (
    SURFACE_CONSUMER,
    SURFACE_ENTERPRISE,
    parse_fleet_url,
    state_key,
)

_JS_PATH = Path(__file__).resolve().parents[1] / "panel" / "src" / "15_enterprise.js"
_SECRET_KEY_RE = re.compile(
    r"(authorization|cookie|sapisid|server.?token|api.?key|x-server-token|configid)",
    re.I,
)
_SECRET_VALUE_RE = re.compile(
    r"AIza[0-9A-Za-z_\-]{10,}|SAPISID(?:1P|3P)?HASH\s+\S+",
    re.I,
)
_PROJECT_NUM_RE = re.compile(r"projects/\d+/")
_METHODS = {
    "detect",
    "quotaReport",
    "listModels",
    "listTasks",
    "getTask",
    "streamTask",
    "listArtifacts",
    "downloadArtifact",
    "listConnectors",
    "createTask",
    "cancelTask",
    "resumeTask",
    "deleteTask",
    "suspendTask",
    "listProjects",
    "mapTask",
    "buildTaskPayload",
}
_DROP_PUBLIC = ("email", "cid", "configId", "authorization", "serverToken", "apiKey")


def current_surface(session: str | None = None) -> str:
    """Return the attached tab's surface. A missing target stays on the consumer path."""
    target = read_session_target() if session is None else read_session_target(session)
    if not target:
        return SURFACE_CONSUMER
    info = parse_fleet_url(str(target.get("url") or ""))
    return info.surface or SURFACE_CONSUMER


def _scrub(value: Any) -> Any:
    if isinstance(value, dict):
        cleaned: dict[str, Any] = {}
        for key, item in value.items():
            if _SECRET_KEY_RE.search(str(key)):
                continue
            cleaned[str(key)] = _scrub(item)
        return cleaned
    if isinstance(value, list):
        return [_scrub(item) for item in value]
    if isinstance(value, str):
        return _PROJECT_NUM_RE.sub("projects/[redacted]/", _SECRET_VALUE_RE.sub("[redacted]", value))
    return value


def _drop_public(data: dict[str, Any]) -> dict[str, Any]:
    for key in _DROP_PUBLIC:
        data.pop(key, None)
    return data


def invoke(method: str, arg: Any = None, *, timeout: int = 60, expected_acct: int | None = None) -> Any:
    """Call one ``ZF_ENTERPRISE`` method inside the attached tab."""
    if method not in _METHODS:
        raise ValueError(f"unknown enterprise method {method}")
    payload = "undefined" if arg is None else json.dumps(arg)
    source = _JS_PATH.read_text(encoding="utf-8")
    guard = ""
    if expected_acct is not None:
        guard = f"""
  const fleetOrigin = location.origin;
  const fleetPath = location.pathname;
  const fleetAccount = fleetPath.match(/\\/u\\/(\\d+)(?:\\/|$)/);
  if (!['https://enterprise.gemini.google.com', 'https://enterprise.gemini.cloud.google'].includes(fleetOrigin) ||
      !/\\/cid\\/[0-9a-f]{{8}}-[0-9a-f]{{4}}-[0-9a-f]{{4}}-[0-9a-f]{{4}}-[0-9a-f]{{12}}(?:\\/|$)/i.test(fleetPath) ||
      /\\/sorry(?:\\/|$)/.test(fleetPath) ||
      Number(fleetAccount ? fleetAccount[1] : 0) !== {int(expected_acct)}) {{
    return JSON.stringify({{ok: false, error: 'enterprise_account_or_surface_mismatch'}});
  }}
"""
    js = "(async () => {\n" + guard + source + f"\n  return JSON.stringify(await ZF_ENTERPRISE.{method}({payload}));\n}})()"
    # A transport failure can occur after a remote mutation has succeeded.
    # Never replay an Enterprise call automatically in that ambiguous case.
    raw = ab_eval(js, timeout=timeout, use_stdin=True, retries=0)
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except Exception:
            pass
    return _scrub(raw)


def public_detect() -> dict[str, Any]:
    """Redacted Consumer/Enterprise detection for the CLI."""
    data = invoke("detect", timeout=30)
    if not isinstance(data, dict):
        return {"ok": False, "surface": current_surface(), "error": "bad_detect"}
    return _drop_public(data)


def enterprise_quota(accts: list[int] | None = None) -> list[dict[str, Any]]:
    """Server-enforced Enterprise quota summary. No GXU pools and no org identifiers."""
    report = invoke("quotaReport", timeout=90)
    if not isinstance(report, dict):
        return [{"ok": False, "surface": SURFACE_ENTERPRISE, "error": "bad_quota"}]
    _drop_public(report)
    acct = int(report.get("authuser") or 0)
    if accts and acct not in {int(a) for a in accts}:
        return []
    return [{
        "ok": bool(report.get("ok")),
        "acct": acct,
        "surface": SURFACE_ENTERPRISE,
        "planLabel": "Enterprise",
        "hasPools": False,
        "isDasher": False,
        "quotaMode": "server-enforced",
        "reasons": list(report.get("reasons") or []),
        "taskCounts": dict(report.get("taskCounts") or {}),
        "taskCount": int(report.get("taskCount") or 0),
        "models": list(report.get("models") or []),
        "modelsVerified": bool(report.get("modelsVerified")),
        "projectCount": int(report.get("projectCount") or 0),
        "error": report.get("error"),
    }]


def enterprise_list_convs(acct: int, limit: int = 20) -> dict[str, Any]:
    """List sanitized Enterprise tasks for one attached account."""
    listed = invoke("listTasks", {"pageSize": max(1, min(50, int(limit))), "limit": int(limit), "singlePage": True}, timeout=60, expected_acct=acct)
    if not isinstance(listed, dict):
        return {"ok": False, "surface": SURFACE_ENTERPRISE, "acct": int(acct), "count": 0, "convs": []}
    convs = []
    for task in listed.get("tasks") or []:
        if not isinstance(task, dict):
            continue
        convs.append({
            "convId": str(task.get("id") or ""),
            "title": str(task.get("title") or "")[:180],
            "state": str(task.get("state") or ""),
            "reason": str(task.get("reason") or ""),
            "agentId": str(task.get("agentId") or ""),
        })
    return {
        "ok": bool(listed.get("ok")),
        "source": "widgetListTasks",
        "surface": SURFACE_ENTERPRISE,
        "acct": int(acct),
        "count": len(convs),
        "convs": convs,
        "error": listed.get("error"),
    }


def scan_items(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Poll Enterprise tasks into the consumer scan shape the watcher already classifies."""
    rows: list[dict[str, Any]] = []
    for item in items:
        task_id = str(item.get("convId") or "")
        got = invoke("getTask", {"taskId": task_id, "agentId": str(item.get("agentId") or "")}, timeout=45, expected_acct=int(item["acct"]))
        mapped: dict[str, Any] = {}
        err = None
        status = 0
        if isinstance(got, dict) and got.get("ok"):
            mapped = got.get("mapped") if isinstance(got.get("mapped"), dict) else {}
            status = 200
        else:
            err = str((got or {}).get("error") or "scan_failed") if isinstance(got, dict) else "scan_failed"
            status = int((got or {}).get("status") or 0) if isinstance(got, dict) else 0
        tail = str(mapped.get("respTail") or "")
        rows.append({
            "name": item.get("name"),
            "acct": int(item.get("acct") or 0),
            "convId": task_id,
            "project": item.get("project"),
            "surface": SURFACE_ENTERPRISE,
            "agentId": str(mapped.get("agentId") or item.get("agentId") or ""),
            "status": status,
            "err": err,
            "promptHead": str(mapped.get("promptHead") or "")[:200],
            "respId": mapped.get("respId"),
            "candState": mapped.get("candState"),
            "tsSec": None,
            "respLen": len(tail),
            "stepCount": int(mapped.get("stepCount") or 0),
            "lastStep": str(mapped.get("lastStep") or "")[:160],
            "steps": [],
            "respTail": tail[:500],
            "respFull": tail[:500],
            "dlUrls": [],
            "zipNames": [],
            "hasApprovalCard": bool(mapped.get("hasApprovalCard")),
            "isFailedTurn": False,
            "panelKind": mapped.get("panelKind"),
            "state": mapped.get("state"),
            "reason": mapped.get("reason"),
        })
    return rows


def _register_task(
    *,
    acct: int,
    name: str,
    task_id: str,
    agent_id: str,
    prompt: str,
    model: str,
    effort: str,
    project: str | None,
    summary: str,
) -> dict[str, Any]:
    from .backend.backoff import MAX_ORIGIN_PROMPT_CHARS
    from .backend.state import load_sessions_raw, load_state, make_action_history_entry, save_sessions_raw, save_state

    start_ev = make_action_history_entry("new_worker", summary, actor="cli", detail=prompt[:300])
    key = state_key(acct, task_id, SURFACE_ENTERPRISE)
    now_ts = int(__import__("time").time())
    with state_lock():
        entries = load_sessions_raw()
        replaced = False
        for entry in entries:
            if int(entry["acct"]) == int(acct) and entry["name"] == name:
                entry["convId"] = task_id
                entry["project"] = project
                entry["surface"] = SURFACE_ENTERPRISE
                if agent_id:
                    entry["agentId"] = agent_id
                entry.pop("reservedUntilTs", None)
                entry.pop("reservedProject", None)
                entry.pop("leaseToken", None)
                replaced = True
                break
        if not replaced:
            rec: dict[str, Any] = {
                "name": name,
                "acct": int(acct),
                "convId": task_id,
                "project": project,
                "surface": SURFACE_ENTERPRISE,
            }
            if agent_id:
                rec["agentId"] = agent_id
            entries.append(rec)
        save_sessions_raw(entries)
        st = load_state()
        st.setdefault("convs", {})[key] = {
            "name": name,
            "acct": int(acct),
            "convId": task_id,
            "project": project,
            "surface": SURFACE_ENTERPRISE,
            "agentId": agent_id,
            "respId": None,
            "promptHead": prompt[:200],
            "candState": [1],
            "stepCount": 1,
            "lastStep": "QUEUED",
            "steps": [],
            "lastChangeTs": now_ts,
            "firstSeenTs": now_ts,
            "lastPollTs": now_ts,
            "errStreak": 0,
            "kind": "LIVE",
            "originSpec": {
                "text": prompt[:MAX_ORIGIN_PROMPT_CHARS],
                "attachments": [],
                "model": model,
                "effort": effort,
                "project": project,
                "failedAccts": [],
                "reruns": 0,
            },
            "history": [start_ev],
        }
        save_state(st)
    broadcast_panel_sync({
        "type": "PROMPT_STARTED",
        "acct": int(acct),
        "convId": task_id,
        "name": name,
        "project": project,
        "surface": SURFACE_ENTERPRISE,
        "promptHead": prompt[:200],
        "historyEvent": start_ev,
    })
    return start_ev


def enterprise_new_worker(
    acct: int,
    prompt: str,
    name: str | None = None,
    model: str | None = None,
    effort: str | None = None,
    register: bool = True,
    project: str | None = None,
    approval: str | None = None,
    force: bool = False,
) -> dict[str, Any]:
    """Create an Enterprise task. Caller already enforced the hub gate and the 15-worker cap."""
    from .backend.state import load_sessions_raw
    from .config import DEFAULT_EFFORT, DEFAULT_MODEL

    use_model = model or DEFAULT_MODEL
    use_effort = effort or DEFAULT_EFFORT
    proj = sanitize_project_name(project)
    worker_name = name
    if worker_name:
        with state_lock():
            for entry in load_sessions_raw():
                if int(entry["acct"]) == int(acct) and entry["name"] == worker_name and entry.get("convId") and not force:
                    raise RuntimeError(f"SLOT_ALREADY_ACTIVE: u/{acct}:{worker_name} already has convId={entry['convId']}")
    created = invoke("createTask", {
        "prompt": prompt,
        "title": prompt[:80] or "Fleet task",
        "model": use_model,
        "effort": use_effort,
        "approvalMode": approval or "ASK",
        "agentId": "",
    }, timeout=90, expected_acct=acct)
    if not isinstance(created, dict) or not created.get("ok") or not created.get("taskId"):
        return {
            "ok": False,
            "name": worker_name,
            "acct": int(acct),
            "convId": None,
            "project": proj,
            "surface": SURFACE_ENTERPRISE,
            "error": (created or {}).get("error") if isinstance(created, dict) else "create_failed",
        }
    task_id = str(created["taskId"])
    agent_id = str(created.get("agentId") or "")
    if not worker_name:
        worker_name = f"u{int(acct)}_{task_id[:6]}"
    if register:
        _register_task(
            acct=int(acct),
            name=worker_name,
            task_id=task_id,
            agent_id=agent_id,
            prompt=prompt,
            model=use_model,
            effort=use_effort,
            project=proj,
            summary=f"Started Enterprise task ({use_model} · {use_effort})",
        )
    return {
        "ok": True,
        "name": worker_name,
        "acct": int(acct),
        "convId": task_id,
        "project": proj,
        "surface": SURFACE_ENTERPRISE,
        "agentId": agent_id,
        "state": created.get("state"),
    }


def enterprise_followup(
    target: dict[str, Any],
    text: str,
    model: str | None = None,
    effort: str | None = None,
    project: str | None = None,
    approval: str | None = None,
) -> dict[str, Any]:
    """Continue an Enterprise worker by creating a successor task and retargeting the slot."""
    from .backend.state import load_sessions_raw, load_state, save_sessions_raw, save_state
    from .config import DEFAULT_EFFORT, DEFAULT_MODEL

    acct = int(target["acct"])
    name = str(target.get("name") or "")
    parent = str(target.get("convId") or "")
    use_model = model or DEFAULT_MODEL
    use_effort = effort or DEFAULT_EFFORT
    proj = sanitize_project_name(project) or target.get("project")
    created = invoke("createTask", {
        "prompt": text,
        "title": (text or "Fleet follow-up")[:80],
        "model": use_model,
        "effort": use_effort,
        "approvalMode": approval or "ASK",
        "agentId": str(target.get("agentId") or ""),
        "parentTaskId": parent,
    }, timeout=90, expected_acct=acct)
    if not isinstance(created, dict) or not created.get("ok") or not created.get("taskId"):
        return {
            "ok": False,
            "name": name,
            "acct": acct,
            "convId": parent,
            "surface": SURFACE_ENTERPRISE,
            "error": (created or {}).get("error") if isinstance(created, dict) else "create_failed",
        }
    task_id = str(created["taskId"])
    agent_id = str(created.get("agentId") or target.get("agentId") or "")
    old_key = state_key(acct, parent, SURFACE_ENTERPRISE)
    new_key = state_key(acct, task_id, SURFACE_ENTERPRISE)
    with state_lock():
        entries = load_sessions_raw()
        for entry in entries:
            if int(entry["acct"]) == acct and entry["name"] == name:
                entry["convId"] = task_id
                entry["surface"] = SURFACE_ENTERPRISE
                if agent_id:
                    entry["agentId"] = agent_id
                if proj:
                    entry["project"] = proj
                break
        save_sessions_raw(entries)
        st = load_state()
        convs = st.setdefault("convs", {})
        prev = convs.get(old_key) or convs.get(f"{acct}:{parent}", {}) or {}
        if not isinstance(prev, dict):
            prev = {}
        else:
            prev = dict(prev)
        prev.update({
            "name": name or prev.get("name"),
            "acct": acct,
            "convId": task_id,
            "parentTaskId": parent,
            "project": proj or prev.get("project"),
            "surface": SURFACE_ENTERPRISE,
            "agentId": agent_id,
            "promptHead": text[:200],
            "candState": [1],
            "stepCount": 1,
            "lastStep": "QUEUED",
            "kind": "LIVE",
        })
        convs[new_key] = prev
        save_state(st)
    return {
        "ok": True,
        "name": name,
        "acct": acct,
        "convId": task_id,
        "parentTaskId": parent,
        "project": proj,
        "surface": SURFACE_ENTERPRISE,
        "agentId": agent_id,
        "state": created.get("state"),
    }


def _mutate(method: str, target: dict[str, Any], *, action: str, summary: str, actor: str) -> dict[str, Any]:
    from .backend.state import record_conv_action

    acct = int(target["acct"])
    task_id = str(target.get("convId") or "")
    res = invoke(method, {"taskId": task_id, "agentId": str(target.get("agentId") or "")}, timeout=45, expected_acct=acct)
    if not isinstance(res, dict):
        return {"ok": False, "name": target.get("name"), "acct": acct, "convId": task_id, "error": "bad_response"}
    res["name"] = target.get("name")
    res["acct"] = acct
    res["convId"] = task_id
    res["surface"] = SURFACE_ENTERPRISE
    if res.get("ok"):
        res["historyEvent"] = record_conv_action(
            acct,
            task_id,
            action,
            summary,
            actor=actor,
            name=str(target.get("name") or ""),
            project=target.get("project"),
        )
    return res


def cancel_task(target: dict[str, Any], *, actor: str = "cli", action: str = "manual_abort", reason: str = "") -> dict[str, Any]:
    """Abort an Enterprise task with ``widgetCancelTask``."""
    return _mutate("cancelTask", target, action=action, summary=reason or "Cancelled Enterprise task", actor=actor)


def resume_task(target: dict[str, Any], *, actor: str = "cli") -> dict[str, Any]:
    """Approve a ``REQUIRES_ACTION`` Enterprise task with ``widgetResumeTask``."""
    return _mutate("resumeTask", target, action="auto_approve", summary="Resumed Enterprise task", actor=actor)


def delete_task(acct: int, task_id: str, agent_id: str = "") -> dict[str, Any]:
    """Delete one Enterprise task. A Business role may receive ``PERMISSION_DENIED``."""
    res = invoke("deleteTask", {"taskId": str(task_id), "agentId": agent_id}, timeout=45, expected_acct=acct)
    if not isinstance(res, dict):
        return {"ok": False, "acct": int(acct), "convId": str(task_id), "error": "bad_response"}
    res["acct"] = int(acct)
    res["convId"] = str(task_id)
    res["surface"] = SURFACE_ENTERPRISE
    return res
