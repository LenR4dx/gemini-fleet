"""Non-interactive ``pi`` / ``agy`` runners and simultaneous parallel multi-lane batch dispatcher."""

from __future__ import annotations

from .lanes import load_lanes

import argparse
import concurrent.futures
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from ..config import (
    AGY_PROFILES_DIR,
    DEFAULT_AGY_MODEL,
    DEFAULT_PI_API_MODEL,
    DEFAULT_PI_OAUTH_MODEL,
    ENV_FILE,
    PI_API_KEYS_DIR,
    PI_API_PROFILES_DIR,
    PI_PROFILES_DIR,
    REPO_ROOT,
    STATE_DIR,
    WEBUI_LAUNCH_MAX_INTERVAL_SECS,
    agy_bin,
    list_profile_dirs,
    pi_bin,
)
from .colab import _refresh_panel_resources
from .probes import discover_agy_models, probe_pi_profile, run_survey
from .profiles import (
    QUOTA_ERR_RE,
    agy_env,
    extract_prompt_meta,
    mark_cooldown,
    read_env_gemini_api_key_slots,
    record_worker_state,
    resolve_env_gemini_api_key_secret,
)


def _run_pgroup(
    cmd: list[str],
    *,
    cwd: str | None,
    env: dict[str, str],
    timeout_s: int,
) -> tuple[int, str, str]:
    """Run in a process group and clean up that group on timeout or interruption."""
    proc = subprocess.Popen(
        cmd,
        cwd=cwd,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        start_new_session=True,
    )
    try:
        out, err = proc.communicate(timeout=timeout_s)
        return proc.returncode, out or "", err or ""
    except BaseException:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except Exception:
            proc.kill()
        try:
            proc.communicate(timeout=5)
        except Exception:
            pass
        raise


def read_prompt(prompt_text: str | None, prompt_file: str | None) -> str:
    if prompt_file:
        return Path(prompt_file).read_text()
    if prompt_text:
        return prompt_text
    raise SystemExit("Must pass --prompt or --prompt-file")


def run_pi_session(
    profile: str,
    mode: str,
    prompt: str,
    *,
    cwd: str | None = None,
    model: str | None = None,
    timeout_s: int = 1800,
    json_mode: bool = False,
) -> dict[str, Any]:
    """Run a non-interactive ``pi`` session via 3P Ultra OAuth (``oauth``) or Gemini API key (``api-key``)."""
    if not load_lanes().get(f"pi-{mode}", False):
        return {"ok": False, "error": "resource_lane_disabled"}
    provider = "google-ai-ultra" if mode == "oauth" else "google"
    use_model = model or (DEFAULT_PI_OAUTH_MODEL if mode == "oauth" else DEFAULT_PI_API_MODEL)
    env = os.environ.copy()
    if mode == "oauth":
        pdir = PI_PROFILES_DIR / profile
        if not pdir.is_dir():
            return {"ok": False, "error": f"pi OAuth profile dir missing: {pdir}"}
    else:
        secret = resolve_env_gemini_api_key_secret(profile)
        if secret:
            env["GEMINI_API_KEY"] = secret
            pdir = PI_API_PROFILES_DIR / profile
            pdir.mkdir(parents=True, exist_ok=True)
        else:
            pdir = PI_PROFILES_DIR / profile
            kf = PI_API_KEYS_DIR / f"{profile}.key"
            if kf.is_file() and kf.stat().st_size > 10:
                env["GEMINI_API_KEY"] = kf.read_text().strip()
                pdir.mkdir(parents=True, exist_ok=True)
            elif not pdir.is_dir():
                return {"ok": False, "error": f"No GOOGLE_GEMINI_API_KEY_* in {ENV_FILE} or pi profile dir for '{profile}'"}

    cmd = [pi_bin(), "--agent-dir", str(pdir), "--provider", provider, "--model", use_model, "--no-session", "-p"]
    if json_mode:
        cmd.extend(["--mode", "json"])
    cmd.append(prompt)

    t0 = time.time()
    svc_key = "pi-oauth" if mode == "oauth" else "pi-api-key"
    wid = f"{svc_key}:{profile}"
    proj_tag, line_tag = extract_prompt_meta(prompt)
    record_worker_state(wid, {
        "service": svc_key, "profile": profile, "project": proj_tag,
        "kind": "WORKING", "statusLine": line_tag, "model": use_model,
        "pid": os.getpid(), "startedTs": int(t0),
    })
    _refresh_panel_resources(async_bg=True)
    finalized = False
    try:
        rc, out_txt, err_txt = _run_pgroup(cmd, cwd=cwd, env=env, timeout_s=timeout_s)
        dt = round(time.time() - t0, 2)
        combined = err_txt + "\n" + out_txt
        if rc != 0 and QUOTA_ERR_RE.search(combined):
            mark_cooldown(svc_key, profile, 1800, combined[-240:])
        record_worker_state(wid, {
            "kind": "DONE" if rc == 0 else "ERROR",
            "statusLine": f"Completed in {dt}s · {line_tag}" if rc == 0 else f"Failed (rc={rc}) · {line_tag}",
            "durationSec": dt, "pid": None,
        })
        finalized = True
        return {
            "ok": rc == 0, "service": svc_key, "profile": profile,
            "model": use_model, "rc": rc, "durationSec": dt,
            "stdoutTail": out_txt[-2000:], "stderrTail": err_txt[-1000:],
        }
    except subprocess.TimeoutExpired:
        record_worker_state(wid, {"kind": "ERROR", "statusLine": f"Timeout after {timeout_s}s", "pid": None})
        finalized = True
        return {"ok": False, "service": f"pi-{mode}", "profile": profile, "error": f"timeout after {timeout_s}s"}
    finally:
        if not finalized:
            record_worker_state(wid, {"kind": "ERROR", "statusLine": f"Interrupted · {line_tag}", "pid": None})
        _refresh_panel_resources(async_bg=True, min_interval_s=0.0)


def run_agy_session(
    profile: str,
    prompt: str,
    *,
    cwd: str | None = None,
    model: str | None = None,
    timeout_s: int = 1800,
    force: bool = False,
) -> dict[str, Any]:
    """Run an isolated commandline ``agy`` session independently of other resource lanes."""
    if not load_lanes()["agy"]:
        return {"ok": False, "error": "resource_lane_disabled"}
    _ = force  # Retained for CLI compatibility; it does not bypass permissions or quotas.
    pdir = AGY_PROFILES_DIR / profile
    if not pdir.is_dir():
        return {"ok": False, "error": f"agy profile dir missing: {pdir}"}
    catalog = discover_agy_models(pdir)
    ids = [entry["id"] for entry in catalog["models"]]
    if catalog["status"] != "DISCOVERED":
        return {"ok": False, "service": "agy", "profile": profile, "error": "model_catalog_unavailable"}
    if model and model not in ids:
        return {"ok": False, "service": "agy", "profile": profile, "error": "model_not_in_profile_catalog", "models": ids}
    if model:
        use_model = model
    elif DEFAULT_AGY_MODEL in ids:
        use_model = DEFAULT_AGY_MODEL
    else:
        use_model = next((candidate for candidate in ids if candidate.startswith("gemini-")), None)
        if not use_model:
            return {"ok": False, "service": "agy", "profile": profile, "error": "no_gemini_model_in_profile_catalog"}
    cmd = [
        agy_bin(), "--no-server",
        "--model", use_model, "--output-format", "json", "-p", prompt,
    ]
    t0 = time.time()
    wid = f"agy:{profile}"
    proj_tag, line_tag = extract_prompt_meta(prompt)
    record_worker_state(wid, {
        "service": "agy", "profile": profile, "project": proj_tag,
        "kind": "WORKING", "statusLine": line_tag, "model": use_model,
        "pid": os.getpid(), "startedTs": int(t0),
    })
    _refresh_panel_resources(async_bg=True)
    finalized = False
    try:
        rc, out_txt, err_txt = _run_pgroup(cmd, cwd=cwd, env=agy_env(pdir), timeout_s=timeout_s)
        dt = round(time.time() - t0, 2)
        combined = err_txt + "\n" + out_txt
        if rc != 0 and QUOTA_ERR_RE.search(combined):
            mark_cooldown("agy", profile, 3600, combined[-240:])
        record_worker_state(wid, {
            "kind": "DONE" if rc == 0 else "ERROR",
            "statusLine": f"Completed in {dt}s · {line_tag}" if rc == 0 else f"Failed (rc={rc}) · {line_tag}",
            "durationSec": dt, "pid": None,
        })
        finalized = True
        return {
            "ok": rc == 0, "service": "agy", "profile": profile,
            "model": use_model, "rc": rc, "durationSec": dt,
            "stdoutTail": out_txt[-2000:], "stderrTail": err_txt[-1000:],
        }
    except subprocess.TimeoutExpired:
        record_worker_state(wid, {"kind": "ERROR", "statusLine": f"Timeout after {timeout_s}s", "pid": None})
        finalized = True
        return {"ok": False, "service": "agy", "profile": profile, "error": f"timeout after {timeout_s}s"}
    finally:
        if not finalized:
            record_worker_state(wid, {"kind": "ERROR", "statusLine": f"Interrupted · {line_tag}", "pid": None})
        _refresh_panel_resources(async_bg=True, min_interval_s=0.0)


def _cmd_dispatch_identity(args: argparse.Namespace, jobs: list[dict[str, Any]], survey: dict[str, Any]) -> int:
    """Identity-bound heterogeneous scheduler dispatch (Web Consumer/Enterprise + AGY + enabled Pi)."""
    from ..account_dispatch import identity_new_worker, list_pending_creations
    from ..backend.dispatch import enqueue_webui_launch, peek_webui_launch_pacer
    from ..backend.state import load_sessions_raw
    from ..scheduler import plan_heterogeneous_dispatch

    ps = survey["prioritySummary"]
    web_accounts = [] if args.skip_web else list((survey.get("web") or {}).get("accounts") or [])
    sessions = load_sessions_raw()
    pending = list_pending_creations()
    pacer = peek_webui_launch_pacer() if web_accounts else {}
    planned = plan_heterogeneous_dispatch(
        jobs,
        web_accounts=web_accounts,
        sessions=sessions,
        pending_creations=pending,
        agy_profiles=list(survey.get("agy") or []),
        pi_api_ready=list(ps.get("tier2a_piApiKeyReady") or []),
        pi_oauth_ready=list(ps.get("tier2b_piOAuthReady") or []),
        pacer_state=pacer,
        max_queue_per_profile=max(1, int(args.max_queue_per_profile)),
    )
    summary_assignments = [
        {k: v for k, v in a.items() if k != "job"}
        for a in planned["assignments"]
    ]
    print(json.dumps({
        "planned": planned["planned"],
        "unassigned": planned["unassigned"],
        "assignments": summary_assignments,
        "unassignedDetails": planned["unassignedDetails"],
    }, indent=2))
    if args.dry_run:
        return 0 if planned["unassigned"] == 0 else 1

    results: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, int(args.max_parallel))) as ex:
        futs: list[concurrent.futures.Future[Any]] = []
        for item in planned["assignments"]:
            job = item["job"]
            prompt = read_prompt(job.get("prompt"), job.get("promptFile"))
            cwd = job.get("cwd") or args.cwd
            if item["service"] == "web":
                if item.get("queued"):
                    if not args.project:
                        results.append({"ok": False, "service": "web", "jobId": item["jobId"], "error": "project_required_for_queued_web_launch"})
                        continue
                    queued = enqueue_webui_launch(
                        args.project,
                        [{"text": prompt, "acct": item["acct"], "name": job.get("name"),
                          "model": item["model"], "effort": item["effort"],
                          "attachments": job.get("attachments") or []}],
                        model=item["model"],
                        effort=item["effort"],
                    )
                    results.append({"ok": bool(queued and queued[0].get("ok")), "service": "web",
                                    "jobId": item["jobId"], "acct": item["acct"], "queued": True,
                                    "queuedFile": queued[0].get("queuedFile") if queued else None})
                else:
                    futs.append(ex.submit(
                        identity_new_worker,
                        int(item["acct"]),
                        prompt,
                        name=job.get("name"),
                        model=item["model"],
                        effort=item["effort"],
                        project=args.project,
                        approval=job.get("approval") or "ASK",
                        attachments=job.get("attachments") or None,
                    ))
            elif item["service"] == "agy":
                futs.append(ex.submit(
                    run_agy_session,
                    item["profile"],
                    prompt,
                    cwd=cwd,
                    model=item["model"],
                ))
            elif item["service"] in ("pi-api-key", "pi-oauth"):
                mode = "api-key" if item["service"] == "pi-api-key" else "oauth"
                futs.append(ex.submit(run_pi_session, item["profile"], mode, prompt, cwd=cwd, model=item.get("model")))
        for f in futs:
            results.append(f.result())
    print(json.dumps({"results": results}, indent=2))
    return 0 if results and all(r.get("ok") for r in results) and planned["unassigned"] == 0 else 1


def cmd_dispatch(args: argparse.Namespace) -> int:
    """Interleave jobs simultaneously across Lane A (Web UI) and Lane B (B1 pi API+OAuth -> B2 agy)."""
    jobs = json.loads(Path(args.jobs).read_text())
    if not isinstance(jobs, list) or not jobs:
        print("jobs file must be a non-empty JSON array of {prompt|promptFile, cwd?, id?}", file=sys.stderr)
        return 2

    survey = run_survey(live_web=not args.skip_web, live_agy_quota=True, live_colab=False)
    from ..identities import IDENTITIES_FILE
    if IDENTITIES_FILE.exists():
        return _cmd_dispatch_identity(args, jobs, survey)
    ps = survey["prioritySummary"]
    remaining = list(jobs)
    plan: list[dict[str, Any]] = []

    lane_a_targets: list[dict[str, Any]] = []
    if not args.skip_web and survey.get("web", {}).get("accounts"):
        try:
            r = subprocess.run(
                [sys.executable, str(REPO_ROOT / "gemini_backend.py"), "list-free", "--json"],
                capture_output=True, text=True, timeout=20,
            )
            if r.returncode == 0 and r.stdout.strip().startswith("["):
                for slot in json.loads(r.stdout):
                    lane_a_targets.append({"lane": "A_web", "target": slot.get("name")})
        except Exception:
            pass

    lane_b_targets: list[dict[str, Any]] = []
    for p in ps["tier2a_piApiKeyReady"]:
        lane_b_targets.append({"lane": "B1_pi-api-key", "service": "pi-api-key", "profile": p})
    for p in ps["tier2b_piOAuthReady"]:
        lane_b_targets.append({"lane": "B1_pi-oauth", "service": "pi-oauth", "profile": p})
    for p in ps["tier3_agyQuotaReady"]:
        lane_b_targets.append({"lane": "B2_agy", "service": "agy", "profile": p})

    a_idx, b_idx = 0, 0
    b_cap = len(lane_b_targets) * max(1, args.max_queue_per_profile)
    while remaining:
        assigned = False
        if a_idx < len(lane_a_targets) and remaining:
            t = lane_a_targets[a_idx]
            a_idx += 1
            plan.append({**t, "tier": t["lane"], "job": remaining.pop(0)})
            assigned = True
        if b_idx < b_cap and lane_b_targets and remaining:
            t = lane_b_targets[b_idx % len(lane_b_targets)]
            b_idx += 1
            plan.append({**t, "tier": t["lane"], "job": remaining.pop(0)})
            assigned = True
        if not assigned:
            break

    print(json.dumps({
        "planned": len(plan),
        "unassigned": len(remaining),
        "assignments": [
            {"tier": x["tier"], "profile": x.get("profile") or x.get("target"), "jobId": x["job"].get("id") or idx}
            for idx, x in enumerate(plan)
        ],
    }, indent=2))
    if args.dry_run:
        return 0

    def _run_web_prompt_batch(web_items: list[tuple[int, dict[str, Any], str]]) -> list[dict[str, Any]]:
        """Dispatch Lane A Web UI items without hitting 60s subprocess timeouts against the 60–120s pacer."""
        if not web_items:
            return []
        # When a project is set and multiple Web UI launches are planned, route through the
        # non-blocking paced launch queue and drain the first slot immediately.
        if args.project and len(web_items) > 1:
            from ..backend.dispatch import drain_webui_launch_queue, enqueue_webui_launch

            reqs = [
                {
                    "text": pr,
                    "name": str(it["target"]),
                    "model": "4 Neon",
                    "effort": "high",
                }
                for _, it, pr in web_items
            ]
            queued = enqueue_webui_launch(args.project, reqs, model="4 Neon", effort="high")
            drained = drain_webui_launch_queue(project=args.project, default_model="4 Neon", default_effort="high")
            out_web: list[dict[str, Any]] = []
            for q_idx, q in enumerate(queued):
                out_web.append({
                    "ok": bool(q.get("ok")),
                    "service": "web",
                    "queued": True,
                    "queuedFile": q.get("queuedFile"),
                    "initialDrain": drained if q_idx == 0 else None,
                })
            return out_web

        # Single Web UI launch (or projectless direct prompt): serialize cleanly with pacer-aware timeout.
        out_web = []
        per_slot_budget = int(max(120.0, WEBUI_LAUNCH_MAX_INTERVAL_SECS)) + 90
        for rank, (idx, it, pr) in enumerate(web_items):
            tf = STATE_DIR / f"dispatch_web_{int(time.time())}_{idx}.prompt.txt"
            tf.write_text(pr)
            cmd = [
                sys.executable, str(REPO_ROOT / "gemini_backend.py"), "prompt", str(it["target"]),
                "--file", str(tf), "--model", "4 Neon", "--effort", "high",
            ]
            if args.project:
                cmd.extend(["--project", args.project])
            timeout_s = per_slot_budget * (rank + 1)
            try:
                r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s)
                out_web.append({
                    "ok": r.returncode == 0,
                    "service": "web",
                    "target": str(it["target"]),
                    "rc": r.returncode,
                    "stdout": (r.stdout or "")[-500:],
                    "stderr": (r.stderr or "")[-300:],
                })
            except subprocess.TimeoutExpired:
                out_web.append({
                    "ok": False,
                    "service": "web",
                    "target": str(it["target"]),
                    "error": f"timeout after {timeout_s}s",
                })
        return out_web

    results: list[dict[str, Any]] = []
    web_items: list[tuple[int, dict[str, Any], str]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, args.max_parallel)) as ex:
        futs: list[concurrent.futures.Future[Any]] = []
        for idx, item in enumerate(plan):
            job = item["job"]
            prompt = read_prompt(job.get("prompt"), job.get("promptFile"))
            cwd = job.get("cwd") or args.cwd
            if item["tier"] == "A_web":
                web_items.append((idx, item, prompt))
            elif item.get("service") == "pi-api-key":
                futs.append(ex.submit(run_pi_session, item["profile"], "api-key", prompt, cwd=cwd))
            elif item.get("service") == "pi-oauth":
                futs.append(ex.submit(run_pi_session, item["profile"], "oauth", prompt, cwd=cwd))
            elif item.get("service") == "agy":
                futs.append(ex.submit(run_agy_session, item["profile"], prompt, cwd=cwd, force=True))
        if web_items:
            futs.insert(0, ex.submit(_run_web_prompt_batch, web_items))
        for f in futs:
            res = f.result()
            if isinstance(res, list):
                results.extend(res)
            elif isinstance(res, subprocess.CompletedProcess):
                results.append({"ok": res.returncode == 0, "service": "web", "stdout": res.stdout[-500:]})
            else:
                results.append(res)
    print(json.dumps({"results": results}, indent=2))
    return 0 if all(r.get("ok") for r in results) else 1
