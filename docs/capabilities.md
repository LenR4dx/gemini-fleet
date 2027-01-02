# Heterogeneous Capability Matrix

This matrix summarizes live-observed capabilities and known limitations across the configured environment without storing emails, organization identifiers, GCP project numbers, tokens, or private task contents. Treat it as an evidence-backed snapshot, not a permanent guarantee of plan entitlements or quotas.

Categories distinguish:
- **Verified (native + Fleet)**: tested live end-to-end through Fleet's identity-bound commands.
- **Native / Org-gated**: present in the platform API or connector catalog, requiring explicit user OAuth consent or permission.
- **Unsupported / Missing**: not supported by the surface or not yet implemented in Fleet.
- **Unknown**: not yet validated live.

| Capability | Web 0 (Enterprise) | Web 1 (Consumer, user-reported Pro) | Web 2 (Consumer, user-reported restricted) | AGY CLI (`gemini0`–`gemini2`) | Colab (`gemini0`) | Pi OAuth / API |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Identity isolation | Verified (salted digest + org target) | Verified (salted digest) | Verified (salted digest) | Verified (3 distinct profiles) | Verified (1 ADC profile) | Disabled (optional lane) |
| Model discovery | Verified (`lookupAppConfig` / WIZ: Auto, Helium, Neon, Hydrogen, Carbon) | Verified (`ChatLayoutSurfaceBootstrapQuery`: Auto, Helium, Neon w/ Low/Med/High) | Verified (`ChatLayoutSurfaceBootstrapQuery`: Auto, Helium, Neon w/ Low/Med/High) | Verified (`agy models` per profile; `gemini2` exposes Hydrogen/Helium) | N/A | Disabled |
| Model verification on task | `Neon` accepted; widget schema omits `effortLevel` | Verified (`Neon High`, `effortVerified: true`) | Verified (`Neon High`, `effortVerified: true`; `Hydrogen` also tested) | Verified (`--model` enforced against profile catalog) | N/A | Disabled |
| Quota visibility | `UNKNOWN` remaining; A/B test confirmed **shares the same Workspace `gemini-5h` and `gemini-weekly` pool as `agy gemini0`** (`-0.56%` 5h / `-0.14%` weekly after one 103k-token task); opt-in only by default in scheduler | Verified (5h GXU, Weekly GXU, Daily bounded credits, reset timestamps) | Verified (5h GXU, Weekly GXU, Daily bounded credits, reset timestamps) | Verified (`agy usage --json` per profile) | Verified (balance units reported live) | Disabled |
| Long/full response retrieval | Verified (`widgetStreamTask`, 13,519 chars lossless, `COMPLETE`, filler excluded, tokenUsage; DOM fallback) | Verified (`hNvQHb` full response text) | Verified (`hNvQHb` full response text) | Verified (JSON stdout) | Verified (stdout + downloaded file) | Disabled |
| Python / code execution | Verified (`run_command` executed `137 * 149 = 20413`) | Verified (built-in sandbox ran `137 * 149 = 20413`) | Verified (sandbox ran `137 * 149 = 20413`) | Verified (local workspace/tool access) | Verified (CPU & GPU T4) | Disabled |
| File upload (`--attach`) | Unsupported (`ENTERPRISE_UPLOAD_UNSUPPORTED`) | Verified (text upload + follow-up context preserved) | Verified (text upload + 2 MiB + 1 byte chunked upload) | Local filesystem access | Upload/exec supported | Disabled |
| File artifact generation & download | Verified (`write_to_file` -> `/workspace/deliverables/...`; `aiplatform` `listArtifacts` + `downloadArtifact` with safety header) | Consumer `.zip` download path implemented & unit-tested | Consumer `.zip` download path implemented & unit-tested | Local filesystem output | Verified (CPU & T4 file download) | Disabled |
| Follow-up continuity | Verified (`parentTaskId` confirmed before retargeting) | Verified (preserved prior attachment marker) | Verified (supported via identity-bound follow-up) | N/A (stateless CLI runs) | N/A | Disabled |
| Cancellation | Verified (`widgetCancelTask` -> `CANCELLED`) | Implemented & unit-tested (`NkpXw`) | Implemented & unit-tested (`NkpXw`) | Verified (local process interruption + recovery on `gemini0`) | Verified (stop command + reaper unit tests) | Disabled |
| Remote deletion on release | Org-gated (`PERMISSION_DENIED` on tested role; safe local release reports `remoteDeleted: false`) | Verified (`remoteDeleted: true`) | Verified (`remoteDeleted: true`) | N/A | Verified (Fleet-owned runtime stopped; foreign runtimes preserved) | Disabled |
| Approval handling | Default `ASK`; explicit `approve` calls `widgetResumeTask` (never auto-approved) | Two-step `approval-card` + `approve --confirm-card --action-index` (unit-tested; **live card unverified**) | Same as Web 1 (**live card unverified**) | Local CLI execution | N/A | Disabled |
| Google Drive connector | Listed in connector catalog (`NOT_REQUIRED_REASON_GOOGLE_ACCOUNT`); **untested** (no unauthorized access) | Feature gate enabled (`drive: true`, `workspaceExtensions: true`); same Consumer `@Google Drive` flow as Web 2 (not separately re-tested) | Verified (non-owner read shared folder file directly via `@Google Drive` prompt with `Neon High`, `effortVerified: true`; no `--attach` or approval card required) | N/A | N/A | Disabled |
| GitHub / GitLab connectors | Listed in connector catalog (requires explicit OAuth consent); **untested** | Not reported in Consumer bootstrap | Not reported in Consumer bootstrap | Local git if authorized | N/A | Disabled |
| Browser-use / remote-vm flags | `lookupAppConfig` reports `browser-use: FEATURE_STATE_OFF`, `remote-vm: FEATURE_STATE_OFF` | N/A | N/A | N/A | N/A | Disabled |

## Notes

- Never infer subscription tier or available models from `TIER1` alone; both Consumer accounts report `TIER1` and `ChatLayoutSurfaceBootstrapQuery` exposes the actual enabled models and feature gates.
- External connectors (Drive, Docs, Sheets, GitHub, GitLab) require explicit user authorization before any test reads or modifies real user resources.
- For centralized file exchange outside browser connectors, see `docs/drive-bridge.md` for the optional `fleet_resources.py drive` bridge backed by the external `google-workspace` plugin (`status`, `info`, `download`, `upload` with SHA-256 readback, `permissions`, `share`, `unshare`).
- Consumer live approval card payload shape has not yet been captured against a real prompt triggering a confirmation card; synthetic tests cover card fingerprinting, change refusal, and ambiguous-submission locking.
