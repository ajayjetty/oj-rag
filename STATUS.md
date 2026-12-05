# Status (2026-12-05)

| Part | State | Tested |
|---|---|---|
| Reading files, table store, search | Built | 11 free tests on Python 3.9.6 and 3.12.8; retrieval run in METRICS.md |
| Five agents and baseline | Built | Answer runs 1 and 2 and the fresh run, claude-opus-5-5 |
| Fresh proof, 33 unseen questions | **Failed**: multi-agent 24 of 33, baseline 30 of 33, 0 invented numbers each | All 9 multi-agent misses were right answers its own checker deleted (fix 2) |
| Fix 3 (checker stops deleting; slim pipeline) | Proposed in eval/FIX-3-PROPOSAL.md | Not built |
| Install guide | README and docs/INSTALL.md | Install with [model] ran on Python 3.12.8 (0.3.0); offline install not checked |

fresh-set-1 is spent. Next, if the owner wants it: build fix 3 (free), then the test plan in the proposal,
about $8.30 in paid runs.

Only the owner decides: paid runs; whether to keep the multi-agent design; making the repository public.
