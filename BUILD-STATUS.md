# Status (2026-12-06)

| Part | State | AI test | Hand test |
|---|---|---|---|
| Reading files, typed tables, search | Built | Retrieval runs (METRICS.md); 22 free tests | Not hand tested by the owner |
| Slim configuration (kept) | Built | Fresh proof 2: 32 of 32, 0 invented | Not hand tested by the owner |
| Full configuration | Built, measured, not kept | Fresh proof 2: 31 of 32 | n/a |
| Security: SELECT-only store, bad-file tolerance | Built | Free tests | n/a |
| HTTP API, chat screen, connectors, local model, governance, run trace command, stored index | Not built | n/a | n/a |
| Enterprise standard documents (LAYERS, EVALUATION, COST, DEPLOY, SCALING, GOVERNANCE, TRACE) | Not written | n/a | n/a |

Open decision: removing the full configuration (the pre-set rule says the configuration not kept is removed),
which also removes the checker that the enterprise standard asks for. Next in the owner's plan: run trace,
then the missing layers, then the documents, then the pre-publish scan.

Only the owner decides: paid runs; making the repository public.
