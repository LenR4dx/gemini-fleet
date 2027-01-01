"""Single-session ``agent-browser`` CDP transport, tab helpers, and fail-closed /sorry gate.

All Chrome evaluations are serialized through ``pool_lock()`` on a single pre-approved
``--session`` so unrelated browser windows never receive unsolicited remote-debugging
prompts and no tab switching or focus stealing occurs during normal API operation.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path
from typing import Any

from .config import BROWSER_SESSION, PANEL_SYNC_CHANNEL, pool_lock
from .surfaces import CONSUMER_ORIGIN, hub_rank, is_fleet_url, parse_fleet_url


class BrowserSessionDetachedError(RuntimeError):
    """Raised fail-closed when the pre-approved ``agent-browser`` session daemon is not running."""


class BrowserWrongOriginError(RuntimeError):
    """Raised fail-closed when the session target is not a Consumer or Enterprise Gemini tab."""


_GEMINI_ORIGIN = CONSUMER_ORIGIN


def _session_runtime_dirs() -> list[Path]:
    uid = os.getuid()
    return [
        Path(f"/run/user/{uid}/agent-browser"),
        Path.home() / ".agent-browser",
        Path("/tmp"),
    ]


def read_session_target(session: str = BROWSER_SESSION) -> dict[str, Any] | None:
    """Read ``<session>.target`` written by ``agent-browser`` without making any CDP call."""
    for base in _session_runtime_dirs():
        target_file = base / f"{session}.target"
        if target_file.exists():
            try:
                data = json.loads(target_file.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    return data
            except Exception:
                continue
    return None


_CDP_UNREACHABLE_TOKENS = (
    "ECONNREFUSED",
    "Connection refused",
    "Cannot connect",
    "not connected",
    "remote debugging",
    "DevToolsActivePort",
    "session_detached",
)

_TRANSIENT_CDP_ERRORS = (
    "Execution context was destroyed",
    "Inspected target navigated",
    "Cannot find context",
    "Target closed",
)

_TAB_RECOVERY_TOKENS = (
    "tab_gone",
    "No target",
    "tab not found",
    "detached target",
    "Target closed",
)


def assert_session_daemon_alive(session: str = BROWSER_SESSION) -> None:
    """Fail closed unless the pre-approved ``agent-browser`` session daemon is already alive.

    Prevents ``ab_eval`` / ``ab_tab_list`` / ``watch`` from ever spawning an unsolicited
    headless browser or triggering repeated Chrome "Allow remote debugging?" dialogs when
    the session is detached.
    """
    for base in _session_runtime_dirs():
        pid_file = base / f"{session}.pid"
        sock_file = base / f"{session}.sock"
        if pid_file.exists():
            try:
                pid = int(pid_file.read_text(encoding="utf-8").strip())
                os.kill(pid, 0)
                if sock_file.exists():
                    return
            except Exception:
                continue
    raise BrowserSessionDetachedError(
        f"agent-browser session {session!r} is not attached (no live daemon/socket); "
        f"attach ONCE and wait for user approval instead of retrying."
    )


def ensure_gemini_tab(
    session: str = BROWSER_SESSION,
    *,
    open_if_missing: bool = False,
    pin: bool = True,
) -> str:
    """Ensure ``session`` is bound to a Consumer or Enterprise Gemini tab before any ``eval``.

    Evaluating JavaScript against an unrelated/throttled tab (e.g., GitHub or ``chrome://``)
    can permanently wedge ``agent-browser``'s single-threaded daemon. Checking ``<session>.target``
    first costs zero CDP RPCs when already pinned to a Fleet origin, and otherwise switches/pins via
    ``tab list --json`` before any ``Runtime.evaluate`` is issued. A missing Fleet tab still opens
    the consumer hub; an Enterprise cid is never invented.
    """
    assert_session_daemon_alive(session)
    tgt = read_session_target(session)
    if tgt and is_fleet_url(str(tgt.get("url") or "")):
        tid = str(tgt.get("targetId") or tgt.get("tabId") or tgt.get("id") or "").strip()
        if tid and (not pin or bool(tgt.get("pinned"))):
            return tid
        if tid:
            ab_tab_pin(tid, session=session)
            return tid

    hub_ref = find_hub_tab_target(session=session)
    if hub_ref:
        ab_tab_select(hub_ref, session=session, pin=pin, keep_live=pin)
        return hub_ref

    if open_if_missing:
        with pool_lock():
            subprocess.check_call(
                ["agent-browser", "--session", session, "tab", "new", f"{_GEMINI_ORIGIN}/u/0/app"],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.STDOUT,
                timeout=30,
            )
        time.sleep(2.0)
        hub_ref = find_hub_tab_target(session=session)
        if hub_ref:
            ab_tab_select(hub_ref, session=session, pin=pin, keep_live=pin)
            return hub_ref

    cur_url = str((tgt or {}).get("url") or "<unknown>")
    raise BrowserWrongOriginError(
        f"agent-browser session {session!r} is on non-Gemini tab {cur_url!r} and no Gemini tab was found; "
        f"refusing to run eval on a non-Gemini tab."
    )


def ab_eval(
    js: str,
    *,
    session: str = BROWSER_SESSION,
    timeout: int = 45,
    retries: int = 2,
    use_stdin: bool = False,
    allow_non_gemini: bool = False,
) -> Any:
    """Evaluate ``js`` inside the attached ``agent-browser`` session under an exclusive lock."""
    assert_session_daemon_alive(session)
    if not allow_non_gemini:
        tgt = read_session_target(session)
        if tgt:
            cur_url = str(tgt.get("url") or "").strip()
            if cur_url and not is_fleet_url(cur_url):
                ensure_gemini_tab(session=session, open_if_missing=False, pin=True)
    last_err: Exception | None = None
    effective_stdin = use_stdin or len(js) > 32768
    cmd = ["agent-browser", "--session", session, "--json", "eval"] + (["--stdin"] if effective_stdin else [js])
    for attempt in range(retries + 1):
        try:
            with pool_lock():
                raw = subprocess.check_output(
                    cmd,
                    input=js if effective_stdin else None,
                    text=True,
                    stderr=subprocess.PIPE,
                    timeout=timeout,
                ).strip()
            if not raw:
                raise RuntimeError("ab_eval returned empty output; execution outcome is unknown")
            try:
                envelope = json.loads(raw)
            except json.JSONDecodeError as exc:
                raise RuntimeError("ab_eval returned invalid JSON; execution outcome is unknown") from exc
            if not isinstance(envelope, dict) or envelope.get("success") is not True or not isinstance(envelope.get("data"), dict):
                raise RuntimeError("ab_eval returned an unsuccessful or invalid response; execution outcome is unknown")
            data = envelope["data"]
            if data.get("unserializable") is not None or "result" not in data:
                raise RuntimeError("ab_eval returned an unserializable result; execution outcome is unknown")
            val = data["result"]
            if isinstance(val, str) and (val.startswith("{") or val.startswith("[")):
                try:
                    return json.loads(val)
                except Exception:
                    return val
            return val
        except subprocess.CalledProcessError as exc:
            out = " ".join(str(part).strip() for part in (exc.output, exc.stderr) if part)
            last_err = RuntimeError(f"ab_eval rc={exc.returncode}: {out[:300]}")
            if attempt < retries and any(tok in out for tok in _TRANSIENT_CDP_ERRORS):
                time.sleep(2.5)
                continue
            raise last_err from None
        except Exception as exc:
            last_err = exc
            msg = str(exc)
            if attempt < retries and any(tok in msg for tok in _TRANSIENT_CDP_ERRORS):
                time.sleep(2.5)
                continue
            raise
    assert last_err is not None
    raise last_err


def ab_tab_list(session: str = BROWSER_SESSION) -> list[dict[str, Any]]:
    """List open tabs inside the already-approved ``agent-browser`` session."""
    assert_session_daemon_alive(session)
    raw = subprocess.check_output(
        ["agent-browser", "--session", session, "tab", "list", "--json"],
        text=True,
        stderr=subprocess.STDOUT,
        timeout=35,
    ).strip()
    data = json.loads(raw)
    if isinstance(data, dict) and isinstance(data.get("tabs"), list):
        return data["tabs"]
    if isinstance(data, dict) and isinstance(data.get("data"), dict) and isinstance(data["data"].get("tabs"), list):
        return data["data"]["tabs"]
    return data if isinstance(data, list) else []


def ab_tab_select(
    idx_or_id: str,
    session: str = BROWSER_SESSION,
    *,
    pin: bool = False,
    keep_live: bool = False,
) -> None:
    """Select an existing tab inside the approved ``agent-browser`` session.

    When ``pin=True``, passes ``--pin-tab`` so ``agent-browser`` stays strictly bound to
    that tab even when the user opens, switches, or closes other browser tabs. When
    ``keep_live=True``, also runs ``tab keep live`` so Chrome does not throttle timers or
    background fetches while the tab is unfocused.
    """
    assert_session_daemon_alive(session)
    cmd = ["agent-browser", "--session", session]
    if pin:
        cmd.append("--pin-tab")
    cmd += ["tab", str(idx_or_id)]
    subprocess.check_call(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.STDOUT,
        timeout=20,
    )
    if keep_live:
        try:
            subprocess.call(
                ["agent-browser", "--session", session, "tab", "keep", "live", str(idx_or_id)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=10,
            )
        except Exception:
            pass


def ab_tab_pin(idx_or_id: str, session: str = BROWSER_SESSION) -> None:
    """Bind, stickily pin (``--pin-tab``), and mark ``keep live`` the Fleet hub tab."""
    ab_tab_select(idx_or_id, session=session, pin=True, keep_live=True)


def find_hub_tab_target(session: str = BROWSER_SESSION) -> str | None:
    """Find the existing Gemini Fleet Control Panel (or live Gemini hub) tab's target ID."""
    try:
        tabs = ab_tab_list(session=session)
    except Exception:
        return None
    prefer = ""
    try:
        current = read_session_target(session)
        prefer = parse_fleet_url(str((current or {}).get("url") or "")).surface
    except Exception:
        prefer = ""
    best: tuple[tuple[int, int], str] | None = None
    for t in tabs:
        url = str(t.get("url") or "")
        ref = str(t.get("targetId") or t.get("tabId") or t.get("id") or "").strip()
        if not ref:
            continue
        rank = hub_rank(url, str(t.get("title") or ""), str(t.get("keep") or ""))
        if rank <= 0:
            continue
        same = 1 if prefer and parse_fleet_url(url).surface == prefer else 0
        score = (rank, same)
        if best is None or score > best[0]:
            best = (score, ref)
    return best[1] if best is not None else None


def check_hub_and_sorry_gate(
    wait_reload_secs: float = 15.0,
    *,
    session: str = BROWSER_SESSION,
    auto_rebind: bool = True,
) -> dict[str, Any]:
    """Wait cleanly if the hub tab is mid-reload; fail closed on ``/sorry`` or wrong origin.

    If ``agent-browser`` drifted onto an unrelated tab (``wrong_origin``) while a pinned/live
    Gemini Fleet Control Panel tab is still open in the background, ``auto_rebind=True``
    re-binds and stickily pins (``--pin-tab`` + ``tab keep live``) back to the hub tab once
    so normal background operation resumes without requiring the user to refocus the tab.
    Never rebinds past a ``/sorry`` bot gate.
    """
    deadline = time.time() + wait_reload_secs
    rebound = False
    js = """(async () => {
      const info = {
        href: location.href,
        origin: location.origin,
        ready: document.readyState,
        hasWiz: !!window.WIZ_global_data?.SNlM0e,
      };
      if (location.hostname.includes('google.com') && location.pathname.startsWith('/sorry')) {
        return JSON.stringify({ ...info, blocked: 'sorry_page' });
      }
      const origin = location.origin;
      const allowed = origin === 'https://gemini.google.com'
        || origin === 'https://enterprise.gemini.google.com'
        || origin === 'https://enterprise.gemini.cloud.google';
      if (!allowed) {
        return JSON.stringify({ ...info, blocked: 'wrong_origin' });
      }
      if (document.readyState !== 'complete' || !window.WIZ_global_data?.SNlM0e) {
        return JSON.stringify({ ...info, reloading: true });
      }
      const surface = origin === 'https://gemini.google.com' ? 'consumer' : 'enterprise';
      return JSON.stringify({ ...info, ok: true, surface });
    })()"""
    while True:
        try:
            st = ab_eval(js, session=session, timeout=20)
            if isinstance(st, dict):
                if st.get("ok"):
                    return st
                if st.get("blocked") == "wrong_origin" and auto_rebind and not rebound:
                    rebound = True
                    hub_ref = find_hub_tab_target(session=session)
                    if hub_ref:
                        try:
                            ab_tab_pin(hub_ref, session=session)
                            continue
                        except Exception:
                            pass
                if st.get("blocked"):
                    return st
        except BrowserSessionDetachedError as exc:
            return {"blocked": "session_detached", "err": str(exc)}
        except BrowserWrongOriginError as exc:
            return {"blocked": "wrong_origin", "err": str(exc)}
        except Exception as exc:
            msg = str(exc)
            if any(tok in msg for tok in _CDP_UNREACHABLE_TOKENS):
                return {"blocked": "cdp_unreachable", "err": msg}
            if auto_rebind and not rebound and any(tok in msg for tok in _TAB_RECOVERY_TOKENS):
                rebound = True
                hub_ref = find_hub_tab_target(session=session)
                if hub_ref:
                    try:
                        ab_tab_pin(hub_ref, session=session)
                        continue
                    except Exception:
                        pass
            if time.time() >= deadline:
                return {"blocked": "eval_error", "err": msg}
        if time.time() >= deadline:
            return {"blocked": "reload_timeout"}
        time.sleep(1.5)


def broadcast_panel_sync(payload: dict[str, Any], *, session: str = BROWSER_SESSION) -> None:
    """Send a zero-focus same-origin ``BroadcastChannel`` update to the live Fleet Control Panel."""
    try:
        ab_eval(
            f"(() => {{ try {{ const c = new BroadcastChannel({json.dumps(PANEL_SYNC_CHANNEL)}); "
            f"c.postMessage({json.dumps(payload)}); c.close(); return true; }} catch (_) {{ return false; }} }})()",
            session=session,
            timeout=8,
            retries=0,
        )
    except Exception:
        pass
