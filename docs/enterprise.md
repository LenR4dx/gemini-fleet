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

Approval is sent as `ASK`, `AUTO`, or `ALWAYS_APPROVE`. The default is `AUTO`. Pass `--approval ASK` or `--approval ALWAYS_APPROVE` on `new-worker` when the Enterprise account should stop for confirmation. The widget schema has no `effortLevel` field, so Fleet stores the requested effort on the local worker record and does not send it.

## Dashboard

Inject the panel on the Enterprise tab the same way as on the consumer hub:

```bash
python3 gemini_panel.py --session gemini-pool inject --seed
```

The account strip shows an Enterprise chip and the note "Enterprise · server-enforced quota". It does not draw GXU bars and it does not hide the worker buttons.

## WSL2

`scripts/connect-wsl-chrome.sh` reads the Windows host from `/etc/resolv.conf` and prints an `agent-browser --cdp` command. It does not attach. Set `GEMINI_CDP_URL` when the host is not that nameserver. A typical portproxy forwards the WSL-visible port to Chrome's localhost debugging port on Windows. Confirm the Allow prompt once, then keep using `--session gemini-pool`.

## Limits

v1 uses the account already signed in on the attached tab. Task follow-up is a new task with `parentTaskId`, not a BardChatUi turn. A task that leaves `WORKING` for `IDLE` is finished for the watcher. File upload is unsupported. Quotas are whatever the Enterprise project enforces; Fleet reports the reason and does not invent a credit pool. `widgetDeleteTask` can be forbidden for a Business role even when cancel is allowed.
