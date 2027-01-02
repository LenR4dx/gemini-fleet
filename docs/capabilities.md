# Heterogeneous Capability Matrix

This matrix summarizes supported behaviors, discovery mechanisms, and known limitations across Gemini Fleet resource surfaces. Actual models, quotas, feature gates, and concurrency limits depend on each signed-in account and organization policy — always inspect live discovery output rather than assuming plan entitlements.

Categories distinguish:
- **Supported**: implemented in Fleet and backed by the surface API.
- **Native / Org-gated**: present in the platform API or connector catalog, requiring explicit user OAuth consent or permission.
- **Unsupported / Missing**: not supported by the surface or not yet implemented in Fleet.
- **Unverified**: implemented or exposed by the surface but not yet validated end-to-end against every live payload variant.

| Capability | Gemini Web (Enterprise) | Gemini Web (Consumer) | AGY CLI | Colab | Pi OAuth / API |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Identity isolation | Supported (locally salted digest + organization-bound target) | Supported (locally salted digest) | Supported (isolated profile directories) | Supported (isolated ADC profiles) | Optional independent lane |
| Model discovery | Supported (`lookupAppConfig` / WIZ catalog) | Supported (`ChatLayoutSurfaceBootstrapQuery` models and thinking levels) | Supported (`agy models` per profile) | N/A | Optional independent lane |
| Model verification on task | Model name accepted; widget schema omits `effortLevel` | Supported (server-verified model and effort on task) | Supported (`--model` validated against profile catalog) | N/A | Optional independent lane |
| Quota visibility | Remaining quota `UNKNOWN` via widget RPC; shares underlying Workspace quota pool with Antigravity CLI on the same Workspace account (opt-in `enterpriseAutoDispatch: false` by default) | Supported (5h GXU, Weekly GXU, Daily bounded credits, reset timestamps) | Supported (`agy usage --json` per profile) | Supported (compute balance units reported live) | Optional independent lane |
| Long/full response retrieval | Supported (`widgetStreamTask` lossless streaming with `completeness` and `tokenUsage`; DOM fallback) | Supported (`hNvQHb` full response text) | Supported (JSON stdout) | Supported (stdout + downloaded file) | Optional independent lane |
| Code / tool execution | Supported (`run_command` / agent tools when enabled) | Supported (built-in sandbox) | Supported (local workspace/tool access) | Supported (CPU & GPU runtimes) | Optional independent lane |
| File upload (`--attach`) | Unsupported (`ENTERPRISE_UPLOAD_UNSUPPORTED`) | Supported (chunked Scotty upload on creation and follow-up) | Local filesystem access | Upload/exec supported | Optional independent lane |
| File artifact generation & download | Supported (`aiplatform` `listArtifacts` + `downloadArtifact` with browser safety encoding and path validation) | Supported (`.zip` download path implemented) | Local filesystem output | Supported (file download) | Optional independent lane |
| Follow-up continuity | Supported (`parentTaskId` confirmed before retargeting) | Supported (preserves conversation and prior attachments) | N/A (stateless CLI runs) | N/A | Optional independent lane |
| Cancellation | Supported (`widgetCancelTask`) | Supported (`NkpXw`) | Supported (local process interruption) | Supported (stop command + idle reaper) | Optional independent lane |
| Remote deletion on release | Org-gated (`PERMISSION_DENIED` on restricted roles; safe local release reports `remoteDeleted: false`) | Supported (`remoteDeleted: true`) | N/A | Supported (Fleet-owned runtimes stopped; foreign runtimes preserved) | Optional independent lane |
| Approval handling | Default `ASK`; explicit `approve` calls `widgetResumeTask` (never auto-approved) | Two-step `approval-card` + `approve --confirm-card --action-index` (live card payload unverified) | Local CLI execution | N/A | Optional independent lane |
| Google Drive connector | Listed in connector catalog (`NOT_REQUIRED_REASON_GOOGLE_ACCOUNT`); org-policy gated and untested | Supported when Google Workspace extension is enabled (`drive: true`, `workspaceExtensions: true`); non-owner shared-folder `@Google Drive` read works without `--attach` | N/A | N/A | Optional independent lane |
| GitHub / GitLab connectors | Listed in connector catalog (requires explicit OAuth consent); untested | Not reported in Consumer bootstrap | Local git when authorized | N/A | Optional independent lane |
| Browser-use / remote-vm flags | Reported dynamically via `lookupAppConfig` (may be `FEATURE_STATE_OFF`) | N/A | N/A | N/A | Optional independent lane |

## Notes

- Never infer subscription tier or available models from `TIER1` alone; inspect `ChatLayoutSurfaceBootstrapQuery` via `python3 gemini_backend.py capabilities` for actual enabled models and feature gates.
- Do not hardcode or assume fixed account concurrency caps; `gemini_fleet/scheduler.py` enforces conservative per-surface defaults (2 concurrent tasks per account/profile unless overridden locally in `account_limits.json`).
- External connectors (Drive, Docs, Sheets, GitHub, GitLab) require explicit user authorization before reading or modifying user resources.
- For centralized file exchange outside browser connectors, see `docs/drive-bridge.md` for the optional `fleet_resources.py drive` bridge backed by the external `google-workspace` plugin (`status`, `info`, `download`, `upload` with SHA-256 readback, `permissions`, `share`, `unshare`).
- Consumer live approval card payload shapes have not yet been verified against a real confirmation prompt; synthetic unit tests cover card fingerprinting, change refusal, and ambiguous-submission locking.
