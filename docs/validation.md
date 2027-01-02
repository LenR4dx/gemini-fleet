# Heterogeneous environment validation

This is a dated-in-context snapshot, not a guarantee of subscription entitlements or future quota. All remote tests used a dedicated test project and harmless prompts. Account identifiers, organization configuration, private task content, and credentials are deliberately omitted.

| Resource | Evidence | Remaining uncertainty |
| :--- | :--- | :--- |
| Web 0, Enterprise | Identity and organization-bound target discovered; Neon task created; successor parent confirmed; rendered response matched the test marker; a running task was cancelled and confirmed `CANCELLED`. Remote deletion returned `PERMISSION_DENIED`; local release reported `remoteDeleted: false`. | Remaining quota, full long-response completeness, artifacts, and organization-specific tools remain unknown. |
| Web 1, Consumer, user-reported Pro | Identity-bound Neon task created; requested extended thinking verified; returned text matched the test marker. A later task read an attached text file and a follow-up read a second attachment while retaining the previous marker. | Plan and capabilities must not be inferred solely from tier codes. Large files and other formats are not yet validated live. |
| Web 2, Consumer, user-reported restricted plan | Identity-bound Hydrogen task created; requested thinking level verified; returned text matched the test marker. A later task read an attached text file and returned its contents. A separate 2 MiB + 1 byte text upload returned a blob after two chunks. | Exact subscription, additional models, other attachment formats, and worker processing of large attachments remain unverified. |
| AGY profiles 0–2 | Three authenticated, distinct identities. Profiles 0 and 2 concurrently read a temporary local file and returned its marker. A profile 0 CLI process was interrupted, its child exited, and a subsequent task succeeded. Profile 1 reported quota exhausted. | Remote-side cancellation semantics and interruption/recovery on each profile remain unverified. |
| Colab | One ADC profile; live identity and a balance of 363.11 CU were observed. Dedicated CPU and T4 runtimes executed code, returned a downloaded marker file, and accepted stop commands; the following session inventory contained no test runtimes. A separate CPU test verified Fleet `colab exec` stopped its own runtime after completion. | Reaper behavior and failure recovery are covered by synthetic tests, not yet a complete live failure-injection test. |
| Pi OAuth / Gemini API | Both lanes disabled in the local configuration. | Optional integration remains unvalidated for this environment. |

The browser reconnected after the host restart through the existing authenticated Chrome profile using loopback CDP in WSL mirrored networking. The three account identities were rediscovered with their original local slots. This demonstrates one reconnection; it does not establish exhaustive recovery or prove zero regressions.

Reproducible read-only checks:

```bash
python3 gemini_backend.py accounts
python3 gemini_backend.py quota 0 1 2
python3 gemini_backend.py list-convs 0 --limit 2
python3 gemini_backend.py list-convs 1 --limit 2
python3 gemini_backend.py list-convs 2 --limit 2
python3 gemini_backend.py pending-creations
python3 fleet_resources.py lane
python3 gemini_panel.py sync-dashboard
python3 -m unittest discover -s tests
python3 panel/build.py --check
python3 -m compileall -q gemini_fleet tests
```

The `accounts`, quota, and listing commands require the pre-attached authenticated browser. `result <worker>` is an explicit read operation; Enterprise uses a temporary background task tab and reports completeness as unknown. Remote creation, follow-ups, cancellation, and deletion change account state or consume quota and should be run only as intentional tests. Do not blindly retry unresolved submissions.

The identity-bound dashboard accepts local snapshots across browser origins. Two consecutive watcher updates displayed three accounts, with no bound workers; six legacy rows without matching identity bindings were omitted. `watch-dashboard` provides periodic refresh while it runs. This is a read-only view: use the identity-bound CLI for actions. Dashboard management actions are not yet implemented.

Identity-bound Consumer approval now has a read-only card inspection and an explicit fingerprint-and-action confirmation path. Synthetic tests cover card changes, identity binding, and ambiguous submissions. No live approval card has yet validated the protocol.

Known gaps include complete long Enterprise results and artifacts, Enterprise uploads, live validation of Consumer approvals, automatic reconciliation after ambiguous outcomes, plan-aware capacity scheduling, and end-to-end live tests of all recovery paths. The identity watcher currently monitors without legacy automatic approval, retry, failover, or cleanup. Existing unbound workers require a separate safe migration; Fleet does not silently attach them to an identity.
