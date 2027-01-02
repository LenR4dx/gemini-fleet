"""Live probes across all 5 resource lanes (Web UI, pi API, pi OAuth, agy CLI, Colab) + survey."""

from __future__ import annotations

import concurrent.futures
import json
import os
import re
import subprocess
import sys
import time
import urllib.request
from pathlib import Path
from typing import Any

from ..config import (
    AGY_PROFILES_DIR,
    COLAB_PROFILES_DIR,
    DEFAULT_AGY_MODEL,
    DEFAULT_MAX_HM_PER_COLAB_ACCT,
    DEFAULT_PI_API_MODEL,
    DEFAULT_PI_OAUTH_MODEL,
    ENV_FILE,
    MAX_WORKERS_PER_ACCOUNT,
    PI_API_KEYS_DIR,
    PI_PROFILES_DIR,
    REPO_ROOT,
    RESOURCES_STATE_FILE,
    SESSIONS_FILE,
    agy_bin,
    atomic_write_json,
    list_profile_dirs,
    pi_bin,
    pid_alive,
    profile_sort_key,
    read_json,
)
from .colab import colab_reaper_status, load_colab_activity
from .lanes import load_lanes
from .profiles import (
    agy_env,
    colab_base_cmd,
    colab_env,
    is_cooled_down,
    load_active_workers,
    read_email_hint,
    read_env_gemini_api_key_slots,
    resolve_live_worker_entry,
    scan_live_cli_processes,
    write_email_hint,
)


def probe_web_accounts(live: bool = True) -> dict[str, Any]:
    """Probe logged-in Gemini Web UI accounts via ``gemini_backend.py quota`` (with cache fallback)."""
    out: dict[str, Any] = {"source": "none", "accounts": [], "error": None}
    backend = REPO_ROOT / "gemini_backend.py"
    if live and backend.is_file():
        try:
            r = subprocess.run([sys.executable, str(backend), "quota"], capture_output=True, text=True, timeout=35)
            if r.returncode == 0 and r.stdout.strip():
                parsed = json.loads(r.stdout)
                if isinstance(parsed, list):
                    accts = []
                    for item in parsed:
                        tier = str(item.get("subscriptionTier") or item.get("tier") or "").strip()
                        tier_u = tier.upper()
                        is_dasher = bool(item.get("isDasherAccount") or item.get("isDasher"))
                        is_tier2 = bool(item.get("isTier2ConsumerAccount"))
                        is_tier1 = bool(item.get("isTier1ConsumerAccount"))
                        is_plus = bool(item.get("isTierNeonConsumerAccount"))
                        pools = item.get("pools") or []
                        # Tier codes are signals, not proof of the actual subscription.
                        is_ultra = False if is_dasher or tier_u == "TIER0" else None
                        if item.get("surface") == "enterprise":
                            plan = "Enterprise"
                        elif is_dasher:
                            plan = "Workspace"
                        elif tier_u == "TIER2" or is_tier2:
                            plan = "TIER2 (plan unknown)"
                        elif tier_u == "TIER1" or is_tier1:
                            plan = "TIER1 (plan unknown)"
                        elif is_plus:
                            plan = "AI Plus"
                        elif tier_u == "TIER0":
                            plan = "Standard"
                        else:
                            plan = tier or "Unknown"
                        p5 = next((p for p in pools if str(p.get("poolType", "")) == "GXU_FIVE_HOURLY"), None)
                        pw = next((p for p in pools if str(p.get("poolType", "")) == "GXU_WEEKLY"), None)
                        pct5 = None if not isinstance(p5, dict) or p5.get("percentageUsed") is None else round(float(p5["percentageUsed"]) * 100.0, 1)
                        pctw = None if not isinstance(pw, dict) or pw.get("percentageUsed") is None else round(float(pw["percentageUsed"]) * 100.0, 1)
                        accts.append({
                            "acct": item.get("acct"),
                            "accountKey": item.get("accountKey"),
                            "ok": item.get("ok", True),
                            "status": "DISCOVERED" if item.get("ok", True) else "UNAVAILABLE",
                            "email": (item.get("email") or "").strip().lower() or None,
                            "plan": plan,
                            "isUltra": is_ultra,
                            "pct5h": pct5,
                            "pctWeekly": pctw,
                            "remaining5h": p5.get("remainingCredits") if isinstance(p5, dict) else None,
                            "remainingWeekly": pw.get("remainingCredits") if isinstance(pw, dict) else None,
                            "reset5h": (p5.get("gxu") or {}).get("windowRefreshesAt") if isinstance(p5, dict) and isinstance(p5.get("gxu"), dict) else None,
                            "resetWeekly": (pw.get("gxu") or {}).get("windowRefreshesAt") if isinstance(pw, dict) and isinstance(pw.get("gxu"), dict) else None,
                            "models": list(item.get("models") or []),
                            "modelsVerified": bool(item.get("modelsVerified")),
                            "capabilities": dict(item.get("capabilities") or {}),
                            "maxWorkers": None,
                            "surface": item.get("surface") or "consumer",
                        })
                    out["source"] = "live_quota"
                    out["accounts"] = accts
                    return out
        except Exception as exc:
            out["error"] = f"live web quota unavailable ({type(exc).__name__}: {exc})"

    raw = read_json(SESSIONS_FILE, None)
    if isinstance(raw, dict):
        by_acct: dict[int, int] = {}
        for s in raw.get("sessions", []):
            if isinstance(s, dict) and "acct" in s:
                a = int(s["acct"])
                by_acct[a] = by_acct.get(a, 0) + 1
        out["source"] = "cached_sessions"
        out["accounts"] = [
            {
                "acct": a,
                "email": None,
                "plan": "Unknown (cached sessions)",
                "isUltra": None,
                "trackedWorkers": cnt,
                "maxWorkers": None,
            }
            for a, cnt in sorted(by_acct.items())
        ]
    return out


def pi_auth_check(agent_dir: Path, provider: str) -> dict[str, Any]:
    try:
        r = subprocess.run(
            [pi_bin(), "auth", "check", "--provider", provider, "--json", "--no-refresh"],
            env={**os.environ, "PI_CODING_AGENT_DIR": str(agent_dir)},
            capture_output=True,
            text=True,
            timeout=12,
        )
        txt = (r.stdout or "").strip()
        if txt.startswith("{"):
            return json.loads(txt)
        return {"status": "error", "reason": (r.stderr or txt)[:160]}
    except Exception as exc:
        return {"status": "error", "reason": str(exc)}


def probe_pi_profile(profile_dir: Path) -> dict[str, Any]:
    name = profile_dir.name
    ultra_chk = pi_auth_check(profile_dir, "google-ai-ultra")
    api_chk = pi_auth_check(profile_dir, "google")
    expires_ms: int | None = None
    auth_data = read_json(profile_dir / "auth.json", None)
    if isinstance(auth_data, dict):
        u = auth_data.get("google-ai-ultra")
        if isinstance(u, dict) and isinstance(u.get("expires"), (int, float)):
            expires_ms = int(u["expires"])
    key_file = PI_API_KEYS_DIR / f"{name}.key"
    has_key_file = key_file.is_file() and key_file.stat().st_size > 10
    oauth_cd, oauth_cd_rem = is_cooled_down("pi-oauth", name)
    api_cd, api_cd_rem = is_cooled_down("pi-api-key", name)
    return {
        "profile": name,
        "dir": str(profile_dir),
        "email": read_email_hint(profile_dir),
        "oauthReady": ultra_chk.get("status") == "ready",
        "oauthStatus": ultra_chk.get("status"),
        "oauthReason": ultra_chk.get("reason"),
        "oauthAccessExpiresMs": expires_ms,
        "oauthCooledDown": oauth_cd,
        "oauthCooldownSec": int(oauth_cd_rem),
        "apiReady": api_chk.get("status") == "ready" or has_key_file,
        "apiSource": "auth.json" if api_chk.get("status") == "ready" else ("key_file" if has_key_file else "none"),
        "apiCooledDown": api_cd,
        "apiCooldownSec": int(api_cd_rem),
    }


def discover_agy_models(profile_dir: Path) -> dict[str, Any]:
    """Read the profile's current model catalog without assuming entitlements."""
    try:
        r = subprocess.run([agy_bin(), "models"], env=agy_env(profile_dir), capture_output=True, text=True, timeout=20)
        if r.returncode != 0:
            return {"status": "UNKNOWN", "models": []}
        models = []
        for line in r.stdout.splitlines():
            fields = line.strip().split("\t", 1)
            if len(fields) == 2 and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:-]*", fields[0]):
                models.append({"id": fields[0], "label": fields[1].strip()[:120]})
        return {"status": "DISCOVERED" if models else "UNKNOWN", "models": models}
    except (OSError, subprocess.TimeoutExpired):
        return {"status": "UNKNOWN", "models": []}


def probe_agy_profile(profile_dir: Path, check_quota: bool = True) -> dict[str, Any]:
    name = profile_dir.name
    env = agy_env(profile_dir)
    email = read_email_hint(profile_dir)
    signed_in = False
    status_err: str | None = None
    try:
        r = subprocess.run([agy_bin(), "login", "--status"], env=env, capture_output=True, text=True, timeout=15)
        out = (r.stdout + "\n" + r.stderr).strip()
        m = re.search(r"Signed in as\s+([^\s()]+@[^\s()]+)", out, re.I)
        if m:
            email = m.group(1).strip().lower()
            write_email_hint(profile_dir, email)
            signed_in = True
        elif r.returncode == 0:
            status_err = "Authentication identity not verified"
        else:
            status_err = out[:160]
    except Exception as exc:
        status_err = str(exc)

    weekly_rem: float | None = None
    weekly_reset: str | None = None
    five_h_rem: float | None = None
    if signed_in and check_quota:
        try:
            r = subprocess.run([agy_bin(), "usage", "--json"], env=env, capture_output=True, text=True, timeout=20)
            if r.returncode == 0 and r.stdout.strip().startswith("{"):
                payload = json.loads(r.stdout)
                for g in payload.get("command", {}).get("data", {}).get("groups", []):
                    if "gemini" in str(g.get("name", "")).lower():
                        for b in g.get("buckets", []):
                            bid = str(b.get("id", ""))
                            if bid == "gemini-weekly" or b.get("window") == "weekly":
                                weekly_rem = float(b.get("remaining_fraction", 0.0))
                                weekly_reset = b.get("reset_time")
                            elif (bid == "gemini-5h" or b.get("window") == "5h") and not b.get("disabled"):
                                five_h_rem = float(b.get("remaining_fraction", 0.0))
        except Exception:
            pass

    cd, cd_rem = is_cooled_down("agy", name)
    model_info = discover_agy_models(profile_dir) if signed_in and check_quota else {"status": "UNKNOWN", "models": []}
    exhausted = (weekly_rem is not None and weekly_rem <= 0.0) or (five_h_rem is not None and five_h_rem <= 0.0)
    quota_status = "EXHAUSTED" if exhausted else ("UNKNOWN" if weekly_rem is None else "READY")
    return {
        "profile": name,
        "dir": str(profile_dir),
        "email": email,
        "signedIn": signed_in,
        "statusErr": status_err,
        "weeklyRemainingPct": None if weekly_rem is None else round(weekly_rem * 100.0, 1),
        "fiveHourRemainingPct": None if five_h_rem is None else round(five_h_rem * 100.0, 1),
        "weeklyReset": weekly_reset,
        "hasGeminiQuota": signed_in and quota_status == "READY" and not cd,
        "quotaStatus": quota_status,
        "modelsStatus": model_info["status"],
        "availableModels": model_info["models"],
        "cooledDown": cd,
        "cooldownSec": int(cd_rem),
    }


def resolve_adc_email(profile_dir: Path) -> str | None:
    """Resolve Google account email for a Colab ADC profile without ever printing tokens."""
    try:
        r = subprocess.run(
            ["gcloud", "auth", "application-default", "print-access-token"],
            env=colab_env(profile_dir),
            capture_output=True,
            text=True,
            timeout=15,
        )
        tok = (r.stdout or "").strip()
        if r.returncode != 0 or not tok:
            return None
        req = urllib.request.Request(
            "https://www.googleapis.com/oauth2/v3/userinfo",
            headers={"Authorization": f"Bearer {tok}"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            info = json.loads(resp.read().decode("utf-8"))
        em = str(info.get("email") or "").strip().lower()
        if "@" in em:
            write_email_hint(profile_dir, em)
            return em
    except Exception:
        pass
    return None


def probe_colab_profile(profile_dir: Path, live: bool = True, resolve_email: bool = False) -> dict[str, Any]:
    name = profile_dir.name
    has_adc = (profile_dir / "adc.json").is_file() or (profile_dir / "gcloud" / "application_default_credentials.json").is_file()
    email = read_email_hint(profile_dir)
    if has_adc and not email and resolve_email:
        email = resolve_adc_email(profile_dir)

    balance: float | None = None
    rate: float | None = None
    active_vms: int | None = None
    live_err: str | None = None
    if has_adc and live:
        try:
            r = subprocess.run(colab_base_cmd(profile_dir) + ["usage"], env=colab_env(profile_dir), capture_output=True, text=True, timeout=20)
            txt = (r.stdout + "\n" + r.stderr).strip()
            if r.returncode == 0:
                m_bal = re.search(r"Current balance:\s*([0-9.]+)", txt)
                m_rate = re.search(r"Usage rate:\s*([0-9.]+)", txt)
                m_act = re.search(r"Active assignments:\s*(\d+)", txt)
                balance = float(m_bal.group(1)) if m_bal else None
                rate = float(m_rate.group(1)) if m_rate else None
                active_vms = int(m_act.group(1)) if m_act else None
            else:
                live_err = txt[:160]
        except Exception as exc:
            live_err = str(exc)

    sessions_meta: list[dict[str, Any]] = []
    sdata = read_json(profile_dir / "sessions.json", None)
    if isinstance(sdata, dict):
        for sname, sval in sorted(sdata.items()):
            if not isinstance(sval, dict):
                continue
            last_ex = sval.get("last_execution")
            sessions_meta.append({
                "name": str(sval.get("name") or sname),
                "machineShape": str(sval.get("machine_shape") or "HIGH_RAM"),
                "accelerator": str(sval.get("accelerator") or "NONE"),
                "endpoint": str(sval.get("endpoint") or ""),
                "lastExecution": last_ex[-1] if isinstance(last_ex, list) and last_ex else None,
                "running": bool(sval.get("running")),
            })

    return {
        "profile": name,
        "dir": str(profile_dir),
        "email": email,
        "hasAdc": has_adc,
        "balanceUnits": balance,
        "usageRatePerHr": rate,
        "activeVms": active_vms if active_vms is not None else len(sessions_meta),
        "maxHmVms": DEFAULT_MAX_HM_PER_COLAB_ACCT if has_adc else 0,
        "sessions": sessions_meta,
        "liveErr": live_err,
    }


def _build_worker_boxes(
    *,
    expected_profiles: list[str],
    env_api_slots: list[dict[str, Any]],
    pi_res: list[dict[str, Any]],
    agy_res: list[dict[str, Any]],
    colab_res: list[dict[str, Any]],
    now_ts: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Build structured ``llmWorkers`` and ``computeWorkers`` cards for the Fleet Control Panel."""
    reg_workers = load_active_workers()
    live_procs = scan_live_cli_processes()

    llm_workers: list[dict[str, Any]] = []
    for s in env_api_slots:
        slot = s["slot"]
        wid = f"pi-api-key:{slot}"
        act = resolve_live_worker_entry(wid, reg_workers, live_procs, now_ts)
        if act and act.get("kind") == "WORKING":
            kind, sline = "WORKING", act.get("statusLine") or f"Running {DEFAULT_PI_API_MODEL}…"
        elif s["cooledDown"]:
            kind, sline = "COOLDOWN", f"Cooldown ({max(1, int(s['cooldownSec'] // 60))}m) · credits depleted / rate-limited"
        elif act and act.get("kind") == "ERROR":
            kind, sline = "ERROR", act.get("statusLine") or "Failed"
        elif act and act.get("kind") == "DONE":
            kind, sline = "FREE", f"Ready · {act.get('statusLine') or 'Finished'}"
        else:
            kind, sline = "FREE", f"Ready ($100/mo AI Studio promo · {s['envVar']})"
        llm_workers.append({
            "id": wid, "service": "pi-api-key", "serviceLabel": "pi·API", "lane": "Lane B1",
            "profile": slot, "name": slot, "project": (act or {}).get("project") if kind == "WORKING" else None,
            "kind": kind, "statusLine": sline, "model": (act or {}).get("model") or DEFAULT_PI_API_MODEL,
            "meta": f"{s['envVar']} · ~/.env", "updatedTs": int((act or {}).get("updatedTs") or now_ts),
            "cooledDown": bool(s["cooledDown"]),
        })

    pi_by = {p["profile"]: p for p in pi_res}
    for prof in sorted(pi_by, key=profile_sort_key):
        p = pi_by.get(prof)
        wid = f"pi-oauth:{prof}"
        act = resolve_live_worker_entry(wid, reg_workers, live_procs, now_ts)
        if act and act.get("kind") == "WORKING":
            kind, sline = "WORKING", act.get("statusLine") or f"Running {DEFAULT_PI_OAUTH_MODEL}…"
        elif not p or not p["oauthReady"]:
            kind, sline = "ERROR", "OAuth missing/expired — run login pi-oauth"
        elif p["oauthCooledDown"]:
            kind, sline = "COOLDOWN", f"OAuth cooldown/expired ({max(1, int(p['oauthCooldownSec'] // 60))}m) — re-login if 7d expired"
        elif act and act.get("kind") == "ERROR":
            kind, sline = "ERROR", act.get("statusLine") or "Failed"
        elif act and act.get("kind") == "DONE":
            kind, sline = "FREE", f"Ready · {act.get('statusLine') or 'Finished'}"
        else:
            kind, sline = "FREE", "Ready ($100/mo × 12m 3P Ultra OAuth)"
        llm_workers.append({
            "id": wid, "service": "pi-oauth", "serviceLabel": "pi·OAuth", "lane": "Lane B1",
            "profile": prof, "name": prof, "project": (act or {}).get("project") if kind == "WORKING" else None,
            "kind": kind, "statusLine": sline, "model": (act or {}).get("model") or DEFAULT_PI_OAUTH_MODEL,
            "meta": (p or {}).get("email") or prof, "updatedTs": int((act or {}).get("updatedTs") or now_ts),
            "cooledDown": bool((p or {}).get("oauthCooledDown")),
        })

    agy_by = {a["profile"]: a for a in agy_res}
    for prof in sorted(agy_by, key=profile_sort_key):
        a = agy_by.get(prof)
        wid = f"agy:{prof}"
        act = resolve_live_worker_entry(wid, reg_workers, live_procs, now_ts)
        wk = (a or {}).get("weeklyRemainingPct")
        wk_txt = f"wk {round(wk)}%" if wk is not None else "signed in"
        if act and act.get("kind") == "WORKING":
            kind, sline = "WORKING", act.get("statusLine") or f"Running {DEFAULT_AGY_MODEL}…"
        elif not a or not a["signedIn"]:
            kind, sline = "ERROR", "Not signed in — run login agy"
        elif act and act.get("kind") == "ERROR":
            kind, sline = "ERROR", act.get("statusLine") or "Failed"
        elif wk is not None and wk <= 0:
            kind, sline = "COOLDOWN", f"Weekly Gemini quota 0% ({(a or {}).get('weeklyReset') or 'awaiting reset'})"
        elif act and act.get("kind") == "DONE":
            kind, sline = "FREE", f"Ready ({wk_txt}) · {act.get('statusLine') or 'Finished'}"
        else:
            kind, sline = "FREE", f"Ready ({wk_txt} · 1 worker/account)"
        llm_workers.append({
            "id": wid, "service": "agy", "serviceLabel": "agy·CLI", "lane": "Lane B2",
            "profile": prof, "name": prof, "project": (act or {}).get("project") if kind == "WORKING" else None,
            "kind": kind, "statusLine": sline, "model": (act or {}).get("model") or DEFAULT_AGY_MODEL,
            "meta": f"{(a or {}).get('email') or prof} · {wk_txt}", "updatedTs": int((act or {}).get("updatedTs") or now_ts),
            "weeklyRemainingPct": wk,
        })

    compute_workers: list[dict[str, Any]] = []
    colab_activity = load_colab_activity()
    colab_by = {c["profile"]: c for c in colab_res}
    for prof in sorted(colab_by, key=profile_sort_key):
        c = colab_by.get(prof)
        if not c or not c["hasAdc"]:
            compute_workers.append({
                "id": f"colab:{prof}:none", "service": "colab", "serviceLabel": "Colab",
                "profile": prof, "session": None, "name": prof, "project": None, "kind": "ERROR",
                "statusLine": "Colab ADC missing — click Setup Gaps", "shape": "no ADC",
                "balanceUnits": None, "usageRatePerHr": 0.0, "meta": f"0/{DEFAULT_MAX_HM_PER_COLAB_ACCT} hm VMs",
                "updatedTs": now_ts,
            })
            continue
        bal = c.get("balanceUnits")
        bal_str = f"{bal:.1f} CU" if bal is not None else "? CU"
        rate = c.get("usageRatePerHr") or 0.0
        sessions = c.get("sessions") or []
        if sessions:
            for sm in sessions:
                sname = sm["name"]
                wid = f"colab:{prof}:{sname}"
                act = resolve_live_worker_entry(wid, reg_workers, live_procs, now_ts)
                act_rec = colab_activity.get(f"{prof}:{sname}") or {}
                act_pid = act_rec.get("pid")
                act_busy_live = bool(act_rec.get("busy")) and (
                    (bool(act_rec.get("detached")) and (now_ts - float(act_rec.get("lastActiveTs") or 0)) <= 120)
                    or (not act_rec.get("detached") and pid_alive(act_pid if isinstance(act_pid, int) else None))
                )
                act_working_live = (
                    bool(act and act.get("kind") == "WORKING")
                    and ((not (act or {}).get("detached")) or (now_ts - float((act or {}).get("updatedTs") or 0)) <= 120)
                )
                accel = sm.get("accelerator") or "NONE"
                shape = "8-core · 50 GB" + (f" · {accel}" if accel != "NONE" else " high-mem")
                # Trust ONLY live OS process / active PID (never stale sessions.json running=true).
                if act_working_live or act_busy_live:
                    kind = "WORKING"
                    sline = (act or {}).get("statusLine") or act_rec.get("statusLine") or f"Executing on {sname}…"
                elif act and act.get("kind") == "ERROR":
                    kind, sline = "ERROR", act.get("statusLine") or f"Error on {sname} — auto-reaping <=60s"
                else:
                    last_ex = sm.get("lastExecution")
                    kind = "IDLE"
                    sline = f"IDLE BILLING ({rate:.2f} CU/hr) — auto-reaping <=60s ({shape})" + (f" · last run {last_ex}" if last_ex else "")
                compute_workers.append({
                    "id": wid, "service": "colab", "serviceLabel": "Colab", "profile": prof,
                    "session": sname, "name": sname, "project": (act or {}).get("project") if kind == "WORKING" else None,
                    "kind": kind, "statusLine": sline, "shape": shape, "balanceUnits": bal, "usageRatePerHr": rate,
                    "meta": f"{prof} · {bal_str} · {rate:.2f} CU/hr · {c.get('activeVms') or len(sessions)}/{c.get('maxHmVms') or 5} VMs",
                    "updatedTs": int((act or {}).get("updatedTs") or act_rec.get("lastActiveTs") or now_ts),
                })
        else:
            compute_workers.append({
                "id": f"colab:{prof}:off", "service": "colab", "serviceLabel": "Colab", "profile": prof,
                "session": None, "name": f"{prof} (off)", "project": None, "kind": "FREE",
                "statusLine": f"0/{c.get('maxHmVms') or 5} VMs running (0.00 CU/hr · torn down · {bal_str} available)",
                "shape": "off · on-demand only", "balanceUnits": bal, "usageRatePerHr": 0.0,
                "meta": f"{c.get('email') or prof} · {bal_str} · 0 CU/hr", "updatedTs": now_ts,
            })
    return (llm_workers, compute_workers)


def run_survey(
    *,
    live_web: bool = True,
    live_agy_quota: bool = True,
    live_colab: bool = True,
    resolve_colab_emails: bool = False,
) -> dict[str, Any]:
    """Run a full cross-account survey across all 5 resource lanes and cache the snapshot."""
    lanes = load_lanes()
    web = probe_web_accounts(live=live_web) if lanes["web"] else {"source": "disabled", "accounts": [], "error": None}
    pi_dirs = list_profile_dirs(PI_PROFILES_DIR) if lanes["pi-oauth"] or lanes["pi-api-key"] else []
    agy_dirs = list_profile_dirs(AGY_PROFILES_DIR) if lanes["agy"] else []
    colab_dirs = list_profile_dirs(COLAB_PROFILES_DIR) if lanes["colab"] else []

    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as ex:
        pi_res = [f.result() for f in [ex.submit(probe_pi_profile, d) for d in pi_dirs]]
        agy_res = [f.result() for f in [ex.submit(probe_agy_profile, d, live_agy_quota) for d in agy_dirs]]
        colab_res = [f.result() for f in [ex.submit(probe_colab_profile, d, live_colab, resolve_colab_emails) for d in colab_dirs]]

    if not lanes["pi-oauth"]:
        for p in pi_res:
            p["oauthReady"] = False
    if not lanes["pi-api-key"]:
        for p in pi_res:
            p["apiReady"] = False
    env_api_slots = read_env_gemini_api_key_slots() if lanes["pi-api-key"] else []
    env_gemini_key = bool(os.environ.get("GEMINI_API_KEY")) if lanes["pi-api-key"] else False
    extra_key_files = (
        sorted(p.stem for p in PI_API_KEYS_DIR.glob("*.key") if p.stat().st_size > 10)
        if PI_API_KEYS_DIR.is_dir()
        else []
    )
    web_ultra = [a for a in web.get("accounts", []) if a.get("isUltra")]
    all_profile_names = sorted(
        {p["profile"] for p in pi_res} | {a["profile"] for a in agy_res} | {c["profile"] for c in colab_res},
        key=profile_sort_key,
    )
    target_ultra_count = len(web_ultra)
    expected_profiles = list(all_profile_names)

    setup_gaps = [
        {"service": "agy", "profile": a["profile"], "reason": "Configured profile is not authenticated"}
        for a in agy_res if not a.get("signedIn")
    ] + [
        {"service": "colab", "profile": c["profile"], "reason": "Configured profile has no ADC credentials"}
        for c in colab_res if not c.get("hasAdc")
    ]

    ready_pi_api = [s["slot"] for s in env_api_slots if s["ready"] and not s["cooledDown"]]
    for p in pi_res:
        if p["apiReady"] and not p["apiCooledDown"] and p["profile"] not in ready_pi_api:
            ready_pi_api.append(p["profile"])
    ready_pi_oauth = [p["profile"] for p in pi_res if p["oauthReady"] and not p["oauthCooledDown"]]
    ready_agy = [a["profile"] for a in agy_res if a["hasGeminiQuota"]]
    ready_colab = [c["profile"] for c in colab_res if c["hasAdc"] and not c.get("liveErr")]
    total_cu = sum(c["balanceUnits"] or 0.0 for c in colab_res if c["hasAdc"])

    now_ts = int(time.time())
    llm_workers, compute_workers = _build_worker_boxes(
        expected_profiles=expected_profiles,
        env_api_slots=env_api_slots,
        pi_res=pi_res if lanes["pi-oauth"] else [],
        agy_res=agy_res,
        colab_res=colab_res,
        now_ts=now_ts,
    )

    report = {
        "ts": now_ts,
        "lanes": lanes,
        "targetUltraCount": target_ultra_count,
        "expectedProfiles": expected_profiles,
        "web": web,
        "pi": pi_res,
        "piApiEnvSlots": env_api_slots,
        "envGeminiApiKey": env_gemini_key,
        "extraApiKeyFiles": extra_key_files,
        "agy": agy_res,
        "colab": colab_res,
        "llmWorkers": llm_workers,
        "computeWorkers": compute_workers,
        "prioritySummary": {
            "tier1_webUiMaxSlots": None,
            "tier1_webUltraAccounts": len(web_ultra),
            "tier2a_piApiKeyReady": ready_pi_api,
            "tier2b_piOAuthReady": ready_pi_oauth,
            "tier3_agyQuotaReady": ready_agy,
            "colabReaper": colab_reaper_status(),
            "tier3_agyAllowedNow": True,
            "colabReadyAccounts": ready_colab,
            "colabMaxHighMemVms": len(ready_colab) * DEFAULT_MAX_HM_PER_COLAB_ACCT,
            "colabTotalComputeUnits": round(total_cu, 2),
        },
        "setupGaps": setup_gaps,
    }
    try:
        atomic_write_json(RESOURCES_STATE_FILE, report)
    except Exception:
        pass
    return report


def print_survey_human(rep: dict[str, Any]) -> None:
    """Print discovered resources without inferring cross-lane account matches."""
    print("=== INDEPENDENT RESOURCE INVENTORY ===")
    web = rep.get("web") or {}
    print(f"Web (source={web.get('source', 'unknown')}):")
    for account in web.get("accounts", []):
        print(f"  u/{account.get('acct')}: {account.get('plan', 'Unknown')} (concurrency unknown)")
    for service in ("pi", "agy", "colab"):
        profiles = rep.get(service) or []
        print(f"{service}: {len(profiles)} configured profile(s)")
        for profile in profiles:
            print(f"  {profile.get('profile')}")
    print(f"Gemini API slots: {len(rep.get('piApiEnvSlots') or [])}")
    print(f"Configured resource setup gaps: {len(rep.get('setupGaps') or [])}")
