"""First-time guided resource overview, prerequisite check, and step-by-step login onboarding."""

from __future__ import annotations

import argparse
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from ..config import (
    AGY_PROFILES_DIR,
    COLAB_PROFILES_DIR,
    COLAB_SCOPES,
    DEFAULT_MAX_HM_PER_COLAB_ACCT,
    ENV_FILE,
    HOME,
    MAX_WORKERS_PER_ACCOUNT,
    ONBOARDING_FILE,
    PI_PROFILES_DIR,
    REPO_ROOT,
    agy_bin,
    atomic_write_json,
    find_bin,
    pi_bin,
    read_json,
)
from .colab import colab_reaper_status
from .probes import pi_auth_check, probe_agy_profile, probe_colab_profile, resolve_adc_email, run_survey
from .profiles import agy_env, write_email_hint

RESOURCE_CATALOG: list[dict[str, str]] = [
    {"lane": "Web", "name": "Gemini Web", "pool": "Account-dependent", "limits": "Concurrency and capabilities require verification", "setup": "Attach an authenticated browser"},
    {"lane": "Pi OAuth", "name": "Pi OAuth", "pool": "Optional", "limits": "Provider-dependent", "setup": "Configure only if needed"},
    {"lane": "Gemini API", "name": "Gemini API keys", "pool": "Optional", "limits": "Provider-dependent", "setup": "Configure only if needed"},
    {"lane": "AGY", "name": "Antigravity CLI", "pool": "Profile-dependent", "limits": "Server-enforced", "setup": "Authenticate each desired profile"},
    {"lane": "Colab", "name": "Colab compute", "pool": "Profile-dependent", "limits": "Usage may consume compute units", "setup": "Configure desired profiles only"},
]


def check_prerequisites(*, live_web_connected: bool = False) -> list[dict[str, Any]]:
    """Inspect required and optional CLI tools plus Chrome remote debugging availability."""
    chrome_candidates = [
        HOME / ".config" / "google-chrome" / "DevToolsActivePort",
        HOME / ".config" / "google-chrome-beta" / "DevToolsActivePort",
        HOME / ".config" / "google-chrome-unstable" / "DevToolsActivePort",
        HOME / ".config" / "chromium" / "DevToolsActivePort",
        HOME / "Library" / "Application Support" / "Google" / "Chrome" / "DevToolsActivePort",
    ]
    chrome_path = next((str(p) for p in chrome_candidates if p.is_file()), None)
    if not chrome_path and live_web_connected:
        chrome_path = "connected via live agent-browser session"
    if not chrome_path:
        try:
            r = subprocess.run(["ps", "-eo", "args="], capture_output=True, text=True, timeout=4)
            if r.returncode == 0 and (
                "agent-browser-linux" in r.stdout
                or "agent-browser-darwin" in r.stdout
                or "--remote-debugging-port" in r.stdout
            ):
                chrome_path = "active Chrome CDP / agent-browser daemon"
        except Exception:
            pass
    tools = [
        ("agent-browser", find_bin("agent-browser"), "npm install -g agent-browser", "Required for Lane A Web UI & Dashboard"),
        ("pi", find_bin("pi", [HOME / "bin" / "pi", HOME / ".pi" / "agent" / "bin" / "pi"]), "Install pi CLI", "Required for Lane B1 (3P Ultra OAuth + Gemini API keys)"),
        ("agy", find_bin("agy", [HOME / "bin" / "agy", HOME / ".local" / "bin" / "agy"]), "Install Antigravity CLI (agy)", "Required for Lane B2 (multi-account CLI fallback)"),
        ("colab", find_bin("colab", [HOME / ".local" / "bin" / "colab"]), "uv tool install google-colab-cli", "Required for Colab compute offload"),
        ("gcloud", find_bin("gcloud"), "Install Google Cloud CLI (gcloud)", "Required for Colab ADC OAuth login"),
        ("chrome-devtools", chrome_path, "Open chrome://inspect/#remote-debugging -> Allow remote debugging", "Required to attach Chrome without launching a fresh profile"),
    ]
    return [
        {"name": name, "installed": bool(path), "path": path, "installHint": hint, "purpose": purpose}
        for name, path, hint, purpose in tools
    ]


def is_onboarding_complete() -> bool:
    data = read_json(ONBOARDING_FILE, None)
    return isinstance(data, dict) and bool(data.get("completed"))


def mark_onboarding_complete(target_accounts: int, gaps_remaining: int) -> dict[str, Any]:
    payload = {
        "completed": True,
        "completedTs": int(time.time()),
        "targetUltraCount": target_accounts,
        "gapsRemaining": gaps_remaining,
    }
    atomic_write_json(ONBOARDING_FILE, payload)
    return payload


def cmd_login(args: argparse.Namespace) -> int:
    """Initialize an isolated per-account profile directory and run (or print) interactive login."""
    svc = args.service
    prof = args.profile
    if svc == "agy":
        pdir = AGY_PROFILES_DIR / prof
        gdir = pdir / ".gemini"
        if not args.print_only:
            gdir.mkdir(parents=True, exist_ok=True)
            pdir.chmod(0o700)
            skills_src = HOME / ".gemini" / "skills"
            skills_dst = gdir / "skills"
            if skills_src.is_dir() and not skills_dst.exists():
                skills_dst.symlink_to(skills_src)
        cmd = [agy_bin(), "login"] + (["--no-browser"] if args.no_browser else [])
        print(f"# Isolated agy OAuth login for profile '{prof}' ({pdir}):")
        print(f"HOME={shlex.quote(str(pdir))} {shlex.join(cmd)}")
        if args.print_only:
            return 0
        rc = subprocess.call(cmd, env=agy_env(pdir))
        if rc == 0:
            info = probe_agy_profile(pdir, check_quota=False)
            print(f"Verified agy profile '{prof}': signedIn={info['signedIn']} email={info['email']}")
        return rc

    if svc in ("pi-oauth", "pi-api-key"):
        pdir = PI_PROFILES_DIR / prof
        if not args.print_only:
            pdir.mkdir(parents=True, exist_ok=True)
            pdir.chmod(0o700)
        if svc == "pi-oauth":
            cmd = [pi_bin(), "auth", "login", "google-ai-ultra"]
            if args.no_browser:
                cmd.append("--no-browser")
        else:
            cmd = [pi_bin(), "auth", "login", "google", "--api-key"]
        print(f"# Isolated {svc} login for profile '{prof}' ({pdir}):")
        print(f"PI_CODING_AGENT_DIR={shlex.quote(str(pdir))} {shlex.join(cmd)}")
        if args.print_only:
            return 0
        rc = subprocess.call(cmd, env={**os.environ, "PI_CODING_AGENT_DIR": str(pdir)})
        if rc == 0:
            if args.email:
                write_email_hint(pdir, args.email)
            prov = "google-ai-ultra" if svc == "pi-oauth" else "google"
            print(f"Verified {svc} profile '{prof}': {pi_auth_check(pdir, prov)}")
        return rc

    if svc == "colab":
        pdir = COLAB_PROFILES_DIR / prof
        gdir = pdir / "gcloud"
        adc_link = pdir / "adc.json"
        if not args.print_only:
            gdir.mkdir(parents=True, exist_ok=True)
            pdir.chmod(0o700)
            gdir.chmod(0o700)
        cmd = ["gcloud", "auth", "application-default", "login", f"--scopes={COLAB_SCOPES}"]
        if args.no_browser:
            cmd.append("--no-launch-browser")
        print(f"# Isolated Colab ADC OAuth login for Ultra profile '{prof}' ({pdir}):")
        print(
            "# NOTE: Ignore gcloud's harmless 'WARNING: Cannot find a quota project to add to ADC' — "
            "do NOT run `gcloud auth application-default set-quota-project` (Colab does not use a GCP quota project)."
        )
        print(
            f"mkdir -p {shlex.quote(str(gdir))} && "
            f"CLOUDSDK_CONFIG={shlex.quote(str(gdir))} {shlex.join(cmd)} && "
            f"ln -sf gcloud/application_default_credentials.json {shlex.quote(str(adc_link))}"
        )
        if args.print_only:
            return 0
        env = os.environ.copy()
        env["CLOUDSDK_CONFIG"] = str(gdir)
        rc = subprocess.call(cmd, env=env)
        if rc == 0:
            if adc_link.is_symlink() or adc_link.exists():
                adc_link.unlink()
            adc_link.symlink_to("gcloud/application_default_credentials.json")
            em = args.email or resolve_adc_email(pdir)
            write_email_hint(pdir, em)
            info = probe_colab_profile(pdir, live=True)
            print(
                f"Verified Colab profile '{prof}': email={info['email']} balance={info['balanceUnits']} CU "
                "(any gcloud quota-project warning above is harmless and can be ignored)"
            )
        return rc

    print(f"Unknown service: {svc}", file=sys.stderr)
    return 2


def build_onboarding_plan(survey: dict[str, Any], prereqs: list[dict[str, Any]]) -> dict[str, Any]:
    """Report each independently configured resource without inventing profiles."""
    web = survey.get("web", {})
    accounts = web.get("accounts") or []
    pi = survey.get("pi") or []
    agy = survey.get("agy") or []
    colab = survey.get("colab") or []
    slots = survey.get("piApiEnvSlots") or []

    def lane(step: int, title: str, profiles: list[dict[str, Any]], key: str) -> dict[str, Any]:
        missing = [p["profile"] for p in profiles if not p.get(key)]
        status = "OPTIONAL" if not profiles else ("NEEDS AUTHENTICATION" if missing else "READY")
        return {"step": step, "title": title, "status": status, "ready": not missing,
                "missingProfiles": missing, "actions": [f"Authenticate configured profile {p}" for p in missing]}

    web_status = "READY" if web.get("source") == "live_quota" and accounts else "UNKNOWN"
    steps = [
        {"step": 1, "title": "Local prerequisites", "status": "READY" if all(t.get("installed") for t in prereqs if t.get("name") in ("agent-browser", "chrome-devtools")) else "NEEDS AUTHENTICATION", "ready": True, "actions": []},
        {"step": 2, "title": "Gemini Web accounts", "status": web_status, "ready": web_status == "READY", "actions": [f"{len(accounts)} account(s) discovered; identities and concurrency require verification."]},
        lane(3, "Pi OAuth profiles", pi, "oauthReady"),
        {"step": 4, "title": "Gemini API keys", "status": "READY" if slots else "OPTIONAL", "ready": True, "actions": []},
        lane(5, "Antigravity profiles", agy, "signedIn"),
        lane(6, "Colab profiles", colab, "hasAdc"),
        {"step": 7, "title": "Dashboard and compute reaper", "status": "OPTIONAL", "ready": True, "actions": ["Start the reaper only for Fleet-owned runtimes after reviewing its scope."]},
    ]
    steps[0]["ready"] = steps[0]["status"] == "READY"
    lanes = survey.get("lanes") or {}
    for step, lane_name in ((2, "web"), (3, "pi-oauth"), (4, "pi-api-key"), (5, "agy"), (6, "colab")):
        if lanes.get(lane_name) is False:
            steps[step - 1].update(status="DISABLED", ready=True, missingProfiles=[], actions=[])
    return {
        "onboardingComplete": is_onboarding_complete(), "resourceCatalog": RESOURCE_CATALOG,
        "prerequisites": prereqs, "targetUltraCount": survey.get("targetUltraCount", 0),
        "expectedProfiles": survey.get("expectedProfiles") or [], "steps": steps,
        "setupGapsCount": len(survey.get("setupGaps", [])),
    }


def _print_onboarding_human(plan: dict[str, Any], survey: dict[str, Any]) -> None:
    print("GEMINI FLEET — INDEPENDENT RESOURCE INVENTORY")
    for step in plan["steps"]:
        print(f"[{step['status']}] {step['title']}")
        for action in step.get("actions", []):
            print(f"  {action}")
    for service in ("pi", "agy", "colab"):
        names = [p.get("profile") for p in survey.get(service, [])]
        print(f"{service}: {', '.join(names) if names else 'optional; none configured'}")
    print(f"Setup gaps in configured resources: {plan['setupGapsCount']}")


def cmd_onboard(args: argparse.Namespace) -> int:
    """Display full resource overview & step user through any missing logins."""
    survey = run_survey(
        live_web=not args.skip_web,
        live_agy_quota=not args.skip_agy_quota,
        live_colab=not args.skip_colab,
        resolve_colab_emails=False,
    )
    prereqs = check_prerequisites(live_web_connected=(survey.get("web", {}).get("source") == "live_quota"))
    plan = build_onboarding_plan(survey, prereqs)

    if args.mark_complete:
        res = mark_onboarding_complete(survey["targetUltraCount"], len(survey.get("setupGaps", [])))
        print(json.dumps(res, indent=2))
        return 0

    if args.json:
        print(json.dumps(plan, indent=2))
        return 0

    _print_onboarding_human(plan, survey)

    if not args.interactive:
        return 0

    if not sys.stdin.isatty():
        print("Non-interactive stdin detected; re-run from an interactive terminal to execute browser OAuth prompts.", file=sys.stderr)
        return 0

    for svc, step_num in (("pi-oauth", 3), ("agy", 5), ("colab", 6)):
        step_info = next((s for s in plan["steps"] if s["step"] == step_num), None)
        missing = (step_info or {}).get("missingProfiles") or []
        if not missing:
            continue
        ans = input(f"\nRun Step {step_num} ({svc}) login for {len(missing)} missing profile(s) ({', '.join(missing)})? [y/N]: ").strip().lower()
        if ans not in ("y", "yes"):
            continue
        for prof in missing:
            print(f"\n--- Logging in {svc} for profile '{prof}' ---")
            login_ns = argparse.Namespace(service=svc, profile=prof, email=None, no_browser=args.no_browser, print_only=False)
            cmd_login(login_ns)

    ans_done = input("\nMark first-run onboarding complete? [Y/n]: ").strip().lower()
    if ans_done in ("", "y", "yes"):
        mark_onboarding_complete(survey["targetUltraCount"], len(survey.get("setupGaps", [])))
        print(f"Saved onboarding marker to {ONBOARDING_FILE}")
    return 0
