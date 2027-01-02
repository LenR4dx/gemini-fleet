# Heterogeneous environment validation

This is a snapshot of authorized live tests using dedicated test projects (`fleet-capability-test`, `fleet-e2e-test`) and harmless prompts. Account identifiers, organization configuration, GCP project numbers, private task contents, and credentials are deliberately omitted.

| Resource | Evidence | Remaining uncertainty |
| :--- | :--- | :--- |
| Web 0, Enterprise | Identity and organization-bound target discovered; `Neon` task created; successor parent confirmed; `widgetStreamTask` retrieved a 13,519-char response losslessly (`completeness: COMPLETE`, `START_MARKER`/`MID_MARKER`/`END_MARKER` all present); `run_command` ran `137 * 149 = 20413`; `write_to_file` saved `/workspace/deliverables/ent_marker.txt`; `artifacts` listed it (skipping directory) and `download` fetched exact 16 bytes (`ENT_ARTIFACT_OK\n`); cancellation confirmed `CANCELLED`; `listConnectors` returned 277 scrubbed connectors (Drive Google-account; GitHub/GitLab/Docs/Sheets require consent). Remote deletion returned `PERMISSION_DENIED`; local release reported `remoteDeleted: false`. | Remaining quota is `UNKNOWN`; Enterprise uploads unsupported; Drive/GitHub live reads/writes untouched without user authorization. |
| Web 1, Consumer, user-reported Pro | Identity-bound `Neon High` task verified (`effortVerified: true`); built-in Python sandbox ran `137 * 149 = 20413`; text attachment and follow-up attachment preserved prior marker; `ChatLayoutSurfaceBootstrapQuery` verified `Auto`, `Helium`, `Neon` (Low/Med/High); live dashboard action bridge released an E2E worker remotely (`remoteDeleted: true`). | Plan must not be inferred solely from `TIER1`; live Consumer approval card payload unverified; large/non-text attachments untested. |
| Web 2, Consumer, user-reported restricted plan | `capabilities` verified `Auto`, `Helium`, `Neon` (Low/Med/High); live `Neon High` task verified (`effortVerified: true`) and Python sandbox ran `137 * 149 = 20413`; text attachment and 2 MiB + 1 byte chunked upload succeeded; non-owner `@Google Drive` read of a shared `reader` folder file succeeded directly without `--attach` or approval card; worker released remotely (`remoteDeleted: true`). | Exact subscription name and limits beyond tested tasks remain unverified; live Consumer approval card payload unverified. |
| AGY profiles 0–2 | Three distinct authenticated identities. All 3 (`gemini0`, `gemini1`, `gemini2`) executed concurrently via `fleet_resources.py dispatch --skip-web` in ~8s, reading a temp local file and returning its exact marker with verified per-profile models (`gemini-4-neon-high` on `gemini0`/`gemini1`, `gemini-4-hydrogen-high` on `gemini2`). Profile 0 local interruption and subsequent run succeeded. | Remote-side cancellation semantics per profile remain unverified. |
| Colab | One ADC profile (`363.11 CU` reported). Dedicated CPU and T4 runtimes executed code, returned downloaded marker files, and stopped cleanly; following session inventory contained no test runtimes. | Reaper failure recovery covered by synthetic tests rather than live failure injection. |
| Pi OAuth / Gemini API | Both lanes persistently disabled in local configuration. | Optional integration remains unvalidated for this environment. |

## End-to-end orchestration & interactive dashboard test

- `python3 gemini_backend.py accounts`, `capabilities`, `quota 0 1 2`, and `fleet_resources.py survey --skip-web --json` discovered 3 Web accounts, 3 AGY profiles, 1 Colab profile, 0 setup gaps, and 2 disabled Pi lanes.
- `fleet_resources.py dispatch --project fleet-e2e-test` launched simultaneously across Enterprise 0 (`4 Neon`), Consumer 1 (`Neon High`, `effortVerified: true`), and AGY `gemini2` (`gemini-4-hydrogen-high`, 4.3s). All three returned exact unique markers; Enterprise returned `completeness: COMPLETE` via `widgetStreamTask`.
- Rebuilt interactive dashboard (`5293` lines, `0` Trusted-Types issues) injected cleanly on Consumer tab, synced all 3 accounts (`ambiguousSlots: 0`, omitting unbound legacy rows), and executed DOM button clicks (`Refresh Now`, `Inspect`, `Fetch Full Result`, two-click `Release`) through `python3 gemini_panel.py process-actions --sync-if-needed` (`handled: 3, refreshRequested: true`), releasing the Consumer worker remotely and resyncing the panel.
- Identity-safe cleanup released the Enterprise worker locally and left 0 unresolved `pending-creations` and 0 active Colab runtimes.

## Reproducible read-only checks

```bash
python3 gemini_backend.py accounts
python3 gemini_backend.py capabilities
python3 gemini_backend.py quota 0 1 2
python3 gemini_backend.py pending-creations
python3 fleet_resources.py lane
python3 fleet_resources.py survey --skip-web
python3 -m unittest discover -s tests
python3 panel/build.py --check
python3 -m compileall -q gemini_fleet tests
```

## Enterprise vs `agy gemini0` isolated quota A/B test

- With zero `agy` prompts executed, one Enterprise Web `Neon` task (`ent-ab-65ea1b`, `103,434` total tokens: `100,603` prompt / `61,940` cached / `1,340` output / `1,491` thinking) reduced `agy gemini0` `gemini-5h` from `0.6987333` → `0.6931418` (`-0.56%`) and `gemini-weekly` (delayed sync +2m) from `0.26888165` → `0.26748377` (`-0.14%`).
- Consumer Web slots `1` and `2` were unchanged across every pool (`0` GXU delta).
- Because Enterprise Web and `agy gemini0` share the same Workspace quota pool while `agy` uses substantially fewer prompt tokens and gives direct local filesystem/terminal access, `fleet_resources.py` now defaults to `enterpriseAutoDispatch: false` (opt-in via `preferredLane: "enterprise"`, `fleet_resources.py policy --enterprise-auto enable`, or direct `gemini_backend.py` commands).

## Centralized Google Drive bridge & Consumer Web `@Google Drive` validation

- **Live `fleet_resources.py drive` round-trip** in a dedicated temporary folder:
  - Automatic OAuth access-token refresh confirmed (`accessTokenExpired: true -> false`, `11/11` scopes preserved).
  - `info` confirmed active folder metadata; unconfirmed `upload`, `share`, and relative-path `download` all failed closed with exit code `2`.
  - `upload --confirm` verified create -> `skipped_identical` -> in-place update with matching MD5, size, and stream-readback SHA-256.
  - `download` to an absolute directory matched size, MD5, SHA-256, and byte-exact `cmp -s`.
  - `share --confirm` verified `reader` creation (`notified: false`), idempotent `already_shared`, and role upgrade `reader -> writer`; `permissions` masked emails by default; `unshare --confirm` removed the permission cleanly; temporary folder was trashed and local staging deleted.
- **Live Consumer Web `@Google Drive` shared-folder read** (dedicated test project `drive-web-test`):
  - Uploaded a harmless probe file to a temporary folder shared `reader` with Consumer Web `slot 2` (non-owner account).
  - Sent a prompt targeting `@Google Drive` with the exact file name, ID, and link (no `--attach`).
  - Worker completed with `Neon High` (`effortVerified: true`, `hasApprovalCard: false`), returned the exact probe token and `317 * 419 = 132,823`, and was released remotely (`remoteDeleted: true`); share removed and folder trashed afterward.

## Remaining gaps

- Live Consumer approval card validation (currently covered by synthetic tests only).
- Enterprise file uploads (`ENTERPRISE_UPLOAD_UNSUPPORTED`).
- Authorized live tests of Enterprise Drive/Docs/Sheets/GitHub/GitLab connectors (and separate re-test of `@Google Drive` on Consumer `slot 1`).
- Live failure-injection testing of Colab reaper and automatic browser reconnection during active multi-account runs (synthetic unit tests cover reconnect backoff, reconciliation, and idempotency).
- Legacy unbound sessions remain preserved separately and require explicit migration if desired; Fleet never silently binds them to an identity.
