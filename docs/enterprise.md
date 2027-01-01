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

`scripts/connect-wsl-chrome.sh` reads the Windows host from `/etc/resolv.conf` and prints an `agent-browser --cdp` command. It does not attach. Set `GEMINI_CDP_URL` when the host is not that nameserver. A typical portproxy forwards the WSL-visible port to Chrome's localhost debugging port on Windows. Confirm the Allow prompt once, then keep using `--session gemini-pool`.

## Limits

After `python3 gemini_backend.py accounts` creates the local identity registry, CLI quota and task listing use identity-bound browser targets. Task creation and other mutations still use the attached tab; they do not yet provide safe automatic routing across mixed surfaces. Account indexes can change when Google accounts are reordered, so do not use this prototype for mixed-account mutations until those paths are migrated. Task follow-up is a new task with `parentTaskId`, not a BardChatUi turn. The watcher reports terminal states as unknown until it can validate the actual result. Full result retrieval and file upload are not implemented. Historical task failure reasons are diagnostics, not authoritative current quota. `widgetDeleteTask` can be forbidden for a Business role even when cancel is allowed. Model lists marked `modelsVerified: false` are fallback hints, not evidence of entitlement.
