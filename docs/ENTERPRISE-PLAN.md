# Enterprise plan: where OJ RAG stands against the OpenJetty enterprise standard

Written 2026-12-06, when the owner made OJ RAG OpenJetty's flagship open-source product. The standard is the
owner's (OpenJetty-work/builds/ENTERPRISE-STANDARD.md). This file says, layer by layer, what exists today,
what is missing, and the order of work. It is updated as each item lands.

## Order of work (owner's instruction, one item at a time)

0. Finish the fix 3 runs already approved: development check, freeze, fresh-set-2, fresh run.
1. Code review of the whole repository, and fixes.
2. Run trace and an `ojrag trace <id>` command; a failed schema check stops that step.
3. The missing layers (table below).
4. The documents the standard lists, each with a free test that proves its claims.
5. Before any publishing: a secret and private-data scan of the full history, and a check that no customer is
   named. The owner decides when it goes public.

## Layers today

| # | Layer | Today | Gap | Needs a download or paid run? |
|---|---|---|---|---|
| 1 | Ingestion | PDF, Word, Excel, CSV, email, text; each piece keeps file, page or cell | Scanned pages are flagged unreadable, not read (no OCR) | OCR engine (download) or a vision model (paid) |
| 2 | Chunking | Four strategies measured (METRICS.md); tables never chunked | None for now | No |
| C | Connectors | Built: read-only database (Postgres, MySQL, SQL Server, SQLite) and SharePoint (Graph, Sites.Selected, delta, file permissions); free tests only (docs/CONNECTORS.md) | Live tests: a database server and a Microsoft 365 test tenant (the owner creates it) | Driver or server download; test tenant |
| 3 | Storage and persistence | Everything rebuilt in memory on each command; raw files read in place | A persistent store; raw files kept; nothing deleted, only marked | No |
| 4 | Typed persistence | Table cells stored typed (number or text) with printed text and cell address | Unit and basis are not their own typed columns | No |
| 5 | Entity resolution | None | Same vendor or customer across sources as one record; merges logged and reversible | No |
| 6 | Ontology | None | Starter ontology generated; experts edit a reviewed file; docs on when it is needed | No (generation by model is paid if used) |
| 7 | Tool registry | Agents and their calls are fixed in code | One registry of every callable tool with typed inputs and outputs | No |
| 8 | Search vs retrieval | Search modes measured (keyword, vector, hybrid, rerank); evidence assembly inside the pipeline | Search and retrieval as separate, named components; neural embeddings not measured | Neural embeddings: paid or a model download |
| 9 | Freshness | None: full rebuild every command | Content hash per piece; re-read and re-embed only changed pieces; full rebuild only on an embedding-model change; answers name the file version | No |
| 10 | Orchestration | Two editions on one answer path (router, search, table agent, answerer); the full configuration is retired (docs/EDITIONS.md) | Enterprise edition accuracy check | Paid check, 42 questions |
| 11 | Guardrails | "Not on file"; every figure cited; enterprise review flags doubtful sentences with reasons and never deletes | Measure the review's flags | Same paid check |
| 12 | Governance and data mesh | Built (enterprise): business-unit data domains with access rules, enforced before search and SQL (docs/GOVERNANCE.md); hash-chained audit log (docs/TRACE.md) | Per-file permissions from source systems (SharePoint connector) | No |
| 13 | Cost | Cost per answer recorded; one model for every agent | Cheap or local model first, escalate when needed; prompt caching | Paid runs to measure |
| 14 | Sovereign deployment | Needs the Anthropic API to answer | Runs inside the customer's network with an open model, same tests passing | Open model and runtime (download) |
| Trace | Run trace | Built (docs/TRACE.md): a trace file per answer, typed input and output per step, a schema check on every model output (a failure stops that step), `ojrag trace <id>` | None | No |

Downloads and paid runs go to the owner first through the orchestrator, with name, source, size, licence and
cost.
