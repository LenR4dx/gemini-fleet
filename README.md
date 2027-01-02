# Gemini Fleet

Gemini Fleet coordinates configured Gemini Web accounts (Consumer and Enterprise), Antigravity CLI profiles, and optional compute resources for a local coding agent. Accounts, models, permissions, concurrency, and quotas are discovered independently — no Ultra subscription, API key, Pi OAuth login, or one-to-one profile mapping is required.

Upstream reference repository: https://github.com/lukehutch/gemini-fleet
Development fork branch: https://github.com/LenR4dx/gemini-fleet/tree/enterprise-support

Historical Ultra-oriented documentation is archived in `docs/legacy-ultra-readme.md`; use the current identity-bound workflow below.

## Get started

Use an existing authenticated Chrome session and your installed dependencies. Do not restart a working browser or create extra logins just to run discovery. For WSL environments, `scripts/connect-wsl-chrome.sh` checks mirrored-network loopback before the older portproxy path. See `docs/enterprise.md`.

```bash
python3 gemini_backend.py accounts
python3 gemini_backend.py capabilities
python3 gemini_backend.py quota  # optionally pass discovered local slots
python3 fleet_resources.py lane
python3 fleet_resources.py survey --skip-web
python3 gemini_backend.py pending-creations
```

`accounts` discovers identities of existing authenticated Gemini tabs and stores locally salted digests without storing account emails or Enterprise configuration IDs. Local slots remain tied to identities even when Google `authuser` indexes reorder. Missing or ambiguous identities fail closed; legacy unbound workers are not silently migrated.

Web, AGY, Colab, Pi OAuth, and Gemini API keys are independent resource lanes. Disable unused optional lanes persistently:

```bash
python3 fleet_resources.py lane pi-oauth disable
python3 fleet_resources.py lane pi-api-key disable
```

AGY does not depend on Pi OAuth or API keys. Colab may be configured for fewer accounts than the Web lane. Only Fleet-owned Colab runtimes are eligible for shutdown/reaping.

## Use as an agent skill

Install the skill as a portable symlink from the repository directory:

```bash
mkdir -p ~/.codex/skills ~/.claude/skills
ln -s "$(pwd -P)" ~/.codex/skills/gemini-fleet
ln -s "$(pwd -P)" ~/.claude/skills/gemini-fleet
```

Start Codex or Claude Code in the target project and ask it to use Gemini Fleet to parallelize independent work.

## Web workers & heterogeneous scheduling

Plan or dispatch jobs across verified accounts and profiles using model, quota, concurrency, attachment, cooldown, and reserve-floor checks:

```bash
python3 fleet_resources.py policy
python3 fleet_resources.py plan --jobs jobs.json
python3 fleet_resources.py dispatch --jobs jobs.json --project example
```

By default, `enterpriseAutoDispatch` is `false` so automatic scheduling prefers AGY CLI and Consumer Web (Enterprise Web and Antigravity CLI profiles signed into the same Google Workspace account share the same Workspace quota pool, while Enterprise agent tasks carry heavier prompt-token overhead). Enterprise Web stays fully supported on demand via `"preferredLane": "enterprise"`, `python3 fleet_resources.py policy --enterprise-auto enable`, or direct `gemini_backend.py` commands. Optional quota reserve floors (`--reserve-weekly`, `--reserve-5h`) keep headroom available for interactive work.

Direct identity-bound Web worker lifecycle:

```bash
python3 gemini_backend.py new-worker 0 'Return a concise analysis.' --name example-worker --project example --model Neon --approval ASK
python3 gemini_backend.py scan --project example --json
python3 gemini_backend.py result example-worker
python3 gemini_backend.py artifacts example-worker
python3 gemini_backend.py download example-worker ./out
python3 gemini_backend.py --project example release example-worker
```

- **Enterprise**: `result` streams lossless output via `widgetStreamTask` (excluding filler steps, reporting `completeness` and `tokenUsage`, with rendered-tab fallback). `artifacts` and `download` use `aiplatform` workspace artifact endpoints with path validation and browser safety encoding. Enterprise defaults to `ASK`; follow-ups require a confirmed `parentTaskId`; uploads remain unsupported (`ENTERPRISE_UPLOAD_UNSUPPORTED`); remote deletion may return `PERMISSION_DENIED` while releasing locally (`remoteDeleted: false`).
- **Consumer**: supports `--attach` on creation and follow-up via identity-bound Scotty uploads. For approval cards, inspect without responding using `python3 gemini_backend.py approval-card <worker>`, then after explicit human authorization run `python3 gemini_backend.py approve <worker> --confirm-card <fingerprint> --action-index <index>` (zero-based `actions` index; unchanged card required). Live Consumer approval card payloads have not yet been verified against a real prompt.
- **Recovery & cleanup**: ambiguous submissions remain reserved in `pending-creations` and are never retried blindly. Inspect or explicitly resolve them with `python3 gemini_backend.py reconcile-creations` (`--resolve <opId> --attach <taskId>` or `--mark-failed`). Project-scoped identity-safe cleanup runs via `python3 gemini_backend.py cleanup --project example --include-done-wait`.

## Interactive Dashboard

Inject the panel into a dedicated authenticated Gemini tab, then run the local bridge watcher:

```bash
python3 gemini_panel.py inject --seed --no-refresh-statuses
python3 gemini_panel.py sync-dashboard
python3 gemini_panel.py watch-dashboard
```

`watch-dashboard` periodically refreshes account/worker/resource snapshots across origins and polls the panel's idempotent action outbox (every 2 seconds by default) to execute dashboard controls (`Refresh Now`, `+ New Worker`, `Fetch Full Result`, `Abort`, two-click `Release`, `Download`, follow-up prompt, Consumer approval card inspection/confirmation, Enterprise approval, and pending-creation reconciliation). For one-shot processing, run `python3 gemini_panel.py process-actions --sync-if-needed`. Legacy sessions without matching identity bindings are omitted rather than attributed by mutable account index.

## Validation

```bash
python3 -m unittest discover -s tests
python3 panel/build.py --check
python3 -m compileall -q gemini_fleet tests
```

See `docs/capabilities.md` for the evidence-backed capability matrix, `docs/validation.md` for live validation records, `docs/enterprise.md` for Enterprise protocol details and WSL connection notes, and `docs/drive-bridge.md` for the optional centralized Google Drive bridge (`fleet_resources.py drive`).
