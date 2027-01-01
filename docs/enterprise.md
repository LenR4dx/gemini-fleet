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
| `quota` | Server-enforced reasons such as `QUOTA_EXHAUSTED` or `CONCURRENCY_LIMIT_REACHED`. There is no GXU 5h/week pool. |
| `upload` / `--attach` | Refused with `ENTERPRISE_UPLOAD_UNSUPPORTED`. Scotty keys are empty on Enterprise. |
| Models | Aliases: Neon → `gemini-4-neon`, Hydrogen → `gemini-4-hydrogen-fast`, Carbon → `gemini-4-carbon`, Helium → `gemini-helium`, Auto → `AUTO`. |

Local state keys for Enterprise workers are `ent:<authuser>:<taskId>` so they cannot collide with a consumer conversation on authuser 0. Consumer keys stay `<authuser>:<convId>`.

Approval is sent as `ASK`, `AUTO`, or `ALWAYS_APPROVE`. The default is `ASK`; other modes require explicit selection. Enterprise approval requests are not automatically approved by the watcher. The widget schema has no `effortLevel` field, so Fleet stores the requested effort on the local worker record and does not send it.

## Dashboard

Inject the panel on the Enterprise tab the same way as on the consumer hub:

```bash
python3 gemini_panel.py --session gemini-pool inject --seed
```

The account strip shows an Enterprise chip and the note "Enterprise · server-enforced quota". It does not draw GXU bars and it does not hide the worker buttons.

## WSL2

`scripts/connect-wsl-chrome.sh` prints an `agent-browser --cdp` command; it does not attach or restart Chrome. It checks Windows Chrome on `http://127.0.0.1:9333` for mirrored WSL networking, then falls back to the nameserver and portproxy. Set `GEMINI_CDP_URL` for a different endpoint. Confirm any browser prompt once, then keep using `--session gemini-pool`.

## Limits

After `python3 gemini_backend.py accounts` creates the local identity registry, newly bound workers use identity-bound browser targets for task operations. Older workers without an identity binding are not routed automatically. Task follow-up is a new task with `parentTaskId`, not a BardChatUi turn; Fleet retargets the local worker only when the server confirms its parent. An unverified successor remains remote and is flagged for reconciliation. The watcher reports terminal states as unknown until the result is validated. `python3 gemini_backend.py result <worker>` reads the rendered agent response in a temporary background tab and reports completeness as unknown; long responses and artifacts need further validation. File upload is unsupported. Historical task failure reasons are diagnostics, not authoritative current quota. `widgetDeleteTask` can be forbidden for a Business role even when cancel is allowed. Model lists marked `modelsVerified: false` are fallback hints, not evidence of entitlement.

With an identity registry, inject the panel in a dedicated Gemini tab and run `python3 gemini_panel.py sync-dashboard` to send a fresh account, worker and resource snapshot to that tab. For periodic refresh, run `python3 gemini_panel.py watch-dashboard` in a separate terminal; it stops on Ctrl+C and shows snapshot age in the panel. The view is read-only; use the identity-bound CLI to manage workers. Legacy rows without a matching identity are omitted rather than attributed by mutable account index.
