# Gemini Enterprise / Business

Fleet keeps the consumer Gemini Web path (`https://gemini.google.com`, integer `authuser`, BardChatUi GraphQL and `batchexecute`) and adds a separate Enterprise backend. A Workspace Business sign-in that redirects to `enterprise.gemini.google.com/cid/...` or `enterprise.gemini.cloud.google/cid/...` is detected from the attached tab. Fleet does not rewrite consumer calls onto the Enterprise host.

## What is different

Enterprise tasks are Discovery Engine widget RPCs (`widgetCreateTask`, `widgetGetTask`, `widgetListTasks`, `widgetResumeTask`, `widgetCancelTask`, `widgetDeleteTask`). The page builds the request from runtime WIZ config. Fleet does not store an API key, server token, cookie, or organization id in git.

| Fleet action | Enterprise behavior |
| :--- | :--- |
| `surface` | Prints a redacted detection (`consumer` or `enterprise`, authuser, model names). |
| `new-worker` | `widgetCreateTask`. Skips the consumer 3-minute launch pacer. Still caps at 15 workers unless `--force`. |
| `prompt` on an existing worker | Creates a successor task with `parentTaskId`, then retargets the slot. |
| `approve` | `widgetResumeTask` when the task is `REQUIRES_ACTION`. |
| `abort` | `widgetCancelTask`. |
| `release` | `widgetDeleteTask` for that tracked task only. A role without that permission gets `PERMISSION_DENIED`; Fleet returns the error. A WORKING task is cancelled first. |
| `result` | Streams lossless events via `widgetStreamTask` (excludes filler steps, reports `completeness` and `tokenUsage`, falls back to rendered background tab if unavailable). |
| `artifacts` / `download` | Lists files via `aiplatform` `/artifacts` (`workspaceArtifacts[].taskArtifactFile`, skipping directories) and downloads via `:download?alt=media` with `X-Goog-Encode-Response-If-Executable: base64` (handles `x-goog-safety-encoding: base64`, rejects path traversal and spoofed hosts). |
| `capabilities` | Reports redacted verified models and scrubbed connector highlights (`widgetFetchConnectorWidgets`, stripping project numbers and server URIs). |
| `quota` | Server-enforced reasons such as `QUOTA_EXHAUSTED` or `CONCURRENCY_LIMIT_REACHED`. There is no GXU 5h/week pool. |
| `upload` / `--attach` | Refused with `ENTERPRISE_UPLOAD_UNSUPPORTED`. Scotty keys are empty on Enterprise. |
| Models | Aliases: Neon → `gemini-4-neon`, Hydrogen → `gemini-4-hydrogen-fast`, Carbon → `gemini-4-carbon`, Helium → `gemini-helium`, Auto → `AUTO`. |

Local state keys for Enterprise workers are `ent:<authuser>:<taskId>` so they cannot collide with a consumer conversation on authuser 0. Consumer keys stay `<authuser>:<convId>`.

Approval is sent as `ASK`, `AUTO`, or `ALWAYS_APPROVE`. The default is `ASK`; other modes require explicit selection. Enterprise approval requests are not automatically approved by the watcher. The widget schema has no `effortLevel` field, so Fleet stores the requested effort on the local worker record and does not send it.

## Dashboard

Inject the panel on the Enterprise tab or any authenticated Gemini tab:

```bash
python3 gemini_panel.py --session gemini-pool inject --seed --no-refresh-statuses
python3 gemini_panel.py --session gemini-pool watch-dashboard
```

The account strip shows an Enterprise chip, verified models, and the note "Enterprise · server-enforced quota" (no GXU bars). With an identity registry, `watch-dashboard` synchronizes all bound accounts across origins and processes idempotent dashboard UI actions via the local CDP bridge.

## WSL2

`scripts/connect-wsl-chrome.sh` prints an `agent-browser --cdp` command; it does not attach or restart Chrome. It checks Windows Chrome on `http://127.0.0.1:9333` for mirrored WSL networking, then falls back to the nameserver and portproxy. Set `GEMINI_CDP_URL` for a different endpoint. Confirm any browser prompt once, then keep using `--session gemini-pool`.

## Limits

After `python3 gemini_backend.py accounts` creates the local identity registry, newly bound workers use identity-bound browser targets for task operations. Older workers without an identity binding are not routed automatically. Task follow-up is a new task with `parentTaskId`, not a BardChatUi turn; Fleet retargets the local worker only when the server confirms its parent. An unverified successor remains remote and is flagged for reconciliation (`reconcile-creations`). The watcher reports terminal states as unknown until `result` validates the stream output. File upload is unsupported. Historical task failure reasons are diagnostics, not authoritative current quota. `widgetDeleteTask` can be forbidden (`PERMISSION_DENIED`) for a Business role even when cancel is allowed. External connectors (Drive, GitHub, GitLab, Docs, Sheets) are cataloged but untouched without explicit user OAuth consent and authorization.
