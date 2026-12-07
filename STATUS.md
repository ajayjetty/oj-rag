# Status (2026-12-06)

| Part | State | AI test | Hand test |
|---|---|---|---|
| Reading files, typed tables, search | Built | Retrieval runs (METRICS.md); 22 free tests | Not hand tested by the owner |
| Standard edition (the slim answer path, default) | Built | Fresh proof 2: 32 of 32, 0 invented | Not hand tested by the owner |
| Enterprise edition (same path plus review flags, audit log) | Built | Development questions: 42 of 42, nothing deleted (editions-1) | Not hand tested by the owner |
| Run trace with schema checks, `ojrag trace` | Built | Free tests | Not hand tested by the owner |
| Audit log (enterprise), `ojrag audit --verify` | Built | Free tests | Not hand tested by the owner |
| Governance (enterprise): data domains, access rules | Built | Free tests | Not hand tested by the owner |
| Database connector (Postgres, MySQL, SQL Server, SQLite) | Built | Free tests (SQLite file, recorded statements) | Not tested against a live server |
| SharePoint connector (Graph, Sites.Selected, delta, permissions) | Built | Free tests (stand-in Graph responses) | Live test needs a Microsoft 365 test tenant the owner creates (docs/CONNECTORS.md) |
| Full configuration | Retired (enterprise replaces it) | Fresh proof 2: 31 of 32 | n/a |
| Security: SELECT-only store, bad-file tolerance | Built | Free tests | n/a |
| Entity resolution (structure-found mentions, reviewed merges, log) | Built | Free tests | Not hand tested by the owner |
| Ontology layer (starter from structure, reviewed file) | Built | Free tests | Not hand tested by the owner |
| Tool registry (four tools, typed and checked) | Built | Free tests | Not hand tested by the owner |
| Stored index and content-hash freshness; file versions in answers | Built | Free tests | Not hand tested by the owner |
| HTTP API, chat screen, Google Drive and mailbox connectors, local model | Not built | n/a | n/a |
| Enterprise standard documents (LAYERS, EVALUATION, COST, DEPLOY, SCALING) | Not written (TRACE, GOVERNANCE written) | n/a | n/a |

Decided 2026-12-06: two editions; full retired.

Only the owner decides: paid runs; making the repository public.
