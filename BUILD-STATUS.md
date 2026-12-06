# Status (2026-12-06)

| Part | State | AI test | Hand test |
|---|---|---|---|
| Reading files, typed tables, search | Built | Retrieval runs (METRICS.md); 22 free tests | Not hand tested by the owner |
| Standard edition (the slim answer path, default) | Built | Fresh proof 2: 32 of 32, 0 invented | Not hand tested by the owner |
| Enterprise edition (same path plus review flags, audit log) | Built | Development questions: 42 of 42, nothing deleted (editions-1) | Not hand tested by the owner |
| Run trace with schema checks, `ojrag trace` | Built | Free tests | Not hand tested by the owner |
| Audit log (enterprise), `ojrag audit --verify` | Built | Free tests | Not hand tested by the owner |
| Governance (enterprise): data domains, access rules | Built | Free tests | Not hand tested by the owner |
| Full configuration | Retired (enterprise replaces it) | Fresh proof 2: 31 of 32 | n/a |
| Security: SELECT-only store, bad-file tolerance | Built | Free tests | n/a |
| HTTP API, chat screen, connectors, local model, stored index | Not built | n/a | n/a |
| Enterprise standard documents (LAYERS, EVALUATION, COST, DEPLOY, SCALING) | Not written (TRACE, GOVERNANCE written) | n/a | n/a |

Decided 2026-12-06: two editions; full retired. Next in the owner's plan: run trace,
then the missing layers, then the documents, then the pre-publish scan.

Only the owner decides: paid runs; making the repository public.
