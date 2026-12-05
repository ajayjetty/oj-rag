# Status (2026-12-05)

| Part | State | Tested |
|---|---|---|
| Reading files, table store, search | Built | 11 free tests on Python 3.9.6 and 3.12.8; retrieval run in METRICS.md |
| Five agents and baseline | Built; fix 1 and fix 2 applied | Answer runs 1 and 2 on claude-opus-5-5 |
| Answer quality, development set | Run 2: multi-agent 40 of 42, baseline 37 of 42 (official scorer); 42 of 42 and 39 of 42 with scorer v2; 0 invented numbers each under v2 | These questions were used to build the fixes, so they are not a clean test |
| Fresh question set, 33 on 11 unseen files | Committed before any run (tag fresh-set-1); code frozen at freeze-fresh-1 | Not run |
| Install guide | README and docs/INSTALL.md | Install with [model] ran on Python 3.12.8 (0.3.0); offline install not checked |

Next: the fresh run, estimated at about $3.03 on claude-opus-5-5, waiting for the owner's yes through the
orchestrator.

Only the owner decides: paid runs; making the repository public.
