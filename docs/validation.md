# Verification & Testing Guide

This guide describes how to validate a local Gemini Fleet setup without storing personal account inventories, emails, organization identifiers, GCP project numbers, quota balances, or task contents in git.

## Automated test & integrity suite

Run these offline checks before committing or after updating dependencies:

```bash
python3 -m unittest discover -s tests
python3 panel/build.py --check
node --check scripts/drive_bridge_helper.js
python3 -m compileall -q gemini_fleet tests
git diff --check
```

- `tests/` covers identity isolation, dispatch locking, pending-creation reconciliation, Consumer approval card safety, Enterprise streaming/artifacts/scrubbing, heterogeneous scheduling policy, dashboard action idempotency, Colab lifecycle/reaping, and the optional Drive bridge.
- `panel/build.py --check` verifies the compiled `gemini_fleet_panel.js` bundle matches `panel/src/*.js`, has zero Trusted-Types violations, and passes `node --check`.

## Reproducible read-only environment checks

Run these against an existing authenticated browser session and local profiles to inspect discovered capabilities without mutating remote state:

```bash
python3 gemini_backend.py accounts
python3 gemini_backend.py capabilities
python3 gemini_backend.py quota
python3 gemini_backend.py pending-creations
python3 fleet_resources.py lane
python3 fleet_resources.py policy
python3 fleet_resources.py survey --skip-web
python3 fleet_resources.py drive status
```

## Optional live verification checklist

When validating live integrations, always use dedicated throwaway test projects/folders, harmless synthetic prompts, and explicit user authorization — then clean up all created workers, shares, and temporary folders afterward.

- **Consumer Web:** create a short identity-bound task (`new-worker`), verify model/effort metadata, test `--attach` upload and follow-up continuity if needed, verify `result`, and release cleanly (`remoteDeleted: true`).
- **Enterprise Web:** verify `surface` detection, lossless `widgetStreamTask` retrieval (`completeness` and `tokenUsage`), artifact listing/downloading (`artifacts` / `download`), `parentTaskId`-checked follow-up, cancellation, and safe release (`remoteDeleted: false` when `widgetDeleteTask` returns `PERMISSION_DENIED`).
- **AGY CLI:** run `fleet_resources.py plan --jobs <file>` and `dispatch --skip-web` to confirm per-profile model catalog validation and parallel local execution.
- **Colab (optional):** verify `colab status`, run a short command on a Fleet-owned runtime, download output, and confirm shutdown leaves zero stray Fleet-owned runtimes.
- **Interactive dashboard:** inject `gemini_panel.py inject --seed --no-refresh-statuses`, sync snapshots, and exercise UI buttons via `process-actions --sync-if-needed` or `watch-dashboard`.
- **Centralized Drive bridge (optional):** in a temporary folder, verify `drive status`, `drive info`, `--confirm` gates on `upload`/`share`/`unshare`, `upload --confirm` (create, `skipped_identical`, update with SHA-256 readback), `download` to an absolute directory, `permissions` masking, Consumer Web `@Google Drive` read of a `reader`-shared folder file, then `unshare` and trash the temporary folder.

## Scheduling & quota architecture note

Enterprise Web and Antigravity CLI profiles signed into the same Google Workspace account share the underlying Workspace quota pool, while Enterprise agent tasks carry higher prompt-token overhead. For that reason, `fleet_resources.py` defaults to `enterpriseAutoDispatch: false` (opt-in via `"preferredLane": "enterprise"`, `python3 fleet_resources.py policy --enterprise-auto enable`, or direct `gemini_backend.py` commands).

## Remaining gaps

- Live Consumer approval card payload validation (currently covered by synthetic tests only).
- Enterprise file uploads (`ENTERPRISE_UPLOAD_UNSUPPORTED`).
- Authorized live validation of Enterprise Drive/Docs/Sheets/GitHub/GitLab connectors.
- Live failure-injection testing of Colab reaper and automatic browser reconnection during active multi-account runs (synthetic unit tests cover reconnect backoff, reconciliation, and idempotency).
- Legacy unbound sessions remain preserved separately and require explicit migration if desired; Fleet never silently binds them to an identity.
