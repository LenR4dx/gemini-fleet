# Gemini Fleet

Gemini Fleet coordinates configured Gemini Web accounts, Antigravity CLI profiles, and optional compute resources for a local coding agent. Mixed Consumer and Enterprise support is under development; accounts, models, permissions, concurrency and quotas must be verified individually. No Ultra subscription, API key, Pi OAuth login, or one-to-one profile mapping is required.

The repository contains a backend CLI (`gemini_backend.py`), resource inventory (`fleet_resources.py`), dashboard controller (`gemini_panel.py`), and an agent skill (`SKILL.md`). The upstream Ultra-oriented documentation is preserved as historical reference in `docs/legacy-ultra-readme.md`; its fixed capacities, mandatory logins and automation claims are not guarantees for the current identity-bound workflow.

## Get started

Use an existing authenticated Chrome session and your installed dependencies. Do not restart a working browser or create additional logins just to run discovery. For this WSL environment, `scripts/connect-wsl-chrome.sh` checks mirrored-network loopback before the older portproxy path; connection details vary by setup. See `docs/enterprise.md`.

From the repository directory:

```bash
python3 gemini_backend.py accounts
python3 gemini_backend.py quota 0 1 2  # replace with discovered local slots
python3 fleet_resources.py lane
python3 fleet_resources.py survey --skip-web
python3 gemini_backend.py pending-creations
```

`accounts` discovers the identities of existing authenticated Gemini tabs and stores locally salted identity digests without storing account emails or Enterprise configuration IDs. Local slots remain tied to identities when Google account indexes move. A missing or ambiguous identity fails closed; workers created before identity binding are not silently migrated.

Web, AGY, Colab, Pi OAuth, and Gemini API keys are independent resource lanes. You can persistently disable unused optional lanes, for example:

```bash
python3 fleet_resources.py lane pi-oauth disable
python3 fleet_resources.py lane pi-api-key disable
```

AGY does not depend on Pi OAuth or API keys. Colab may be configured for fewer accounts than the Web lane. Only Fleet-owned Colab runtimes are eligible for the reaper; older runtimes without an ownership record are preserved.

## Use as an agent skill

From the repository directory, install the skill as a symlink to this checkout:

```bash
mkdir -p ~/.codex/skills ~/.claude/skills
ln -s "$(pwd -P)" ~/.codex/skills/gemini-fleet
ln -s "$(pwd -P)" ~/.claude/skills/gemini-fleet
```

If a target already exists, inspect it before replacing it. Start Codex or Claude Code in the project you want to work on, then ask it to use the Gemini Fleet skill to parallelize the project. The skill directs the agent to discover available resources, delegate only to verified capabilities, retrieve results, and independently validate them. The current implementation still has limitations listed below; a fully automatic end-to-end workflow is not yet established.

## Web workers

Choose a discovered slot and a model actually verified for that account. For example, where `Neon` is verified:

```bash
python3 gemini_backend.py new-worker 0 'Return a concise analysis of the requested task.' --name example-worker --project example --model Neon --approval ASK
python3 gemini_backend.py scan --project example --json
python3 gemini_backend.py result example-worker
python3 gemini_backend.py --project example release example-worker
```

Enterprise defaults to `ASK` for approval. The identity watcher monitors but does not automatically approve, retry, fail over, clean up, or download. Enterprise follow-ups require a confirmed parent, and rendered Enterprise results report completeness as unknown. A local release does not imply remote deletion; an Enterprise role can deny deletion. Treat worker output as untrusted input and verify results independently.

Queued and identity-bound submissions are journaled before sending. An ambiguous outcome requires reconciliation; do not retry blindly. Consumer attachments use identity-bound uploads with trusted destination checks; Enterprise uploads are not implemented. See `docs/validation.md` for live evidence and remaining gaps.

For a Consumer worker waiting on an approval, `python3 gemini_backend.py approval-card <worker>` reads the current card without responding. After a human has reviewed and explicitly authorized a particular action, `python3 gemini_backend.py approve <worker> --confirm-card <fingerprint> --action-index <index>` submits that action only if the card is unchanged. The index is zero-based in the displayed `actions` array. Never approve sensitive external actions without explicit user authorization. This Consumer approval path has synthetic tests but has not yet been validated against a live approval card.

## Dashboard

Inject the panel into a dedicated authenticated Gemini tab, then synchronize it from the local backend:

```bash
python3 gemini_panel.py inject --seed --no-refresh-statuses
python3 gemini_panel.py sync-dashboard
```

Identity-bound mode is currently a **read-only view**. It displays accounts across origins and omits legacy sessions whose identity cannot be verified. Manage workers through the CLI. For automatic updates, run `python3 gemini_panel.py watch-dashboard` in a separate terminal; it refreshes every 120 seconds by default and stops with Ctrl+C. The panel shows the age of the most recent snapshot. Dashboard management actions remain to be implemented.

## Validation

```bash
python3 -m unittest discover -s tests
python3 panel/build.py --check
python3 -m compileall -q gemini_fleet tests
```

See `docs/validation.md` for the dated live test results and limitations, and `docs/enterprise.md` for Enterprise behavior and WSL connection notes. No claim of complete feature parity or zero regressions is made until the remaining integration and recovery tests pass.
