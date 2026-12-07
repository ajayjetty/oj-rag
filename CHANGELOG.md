# Changelog

## 0.15.0 (2026-12-07)
- Enterprise-standard documents: docs/LAYERS.md, EVALUATION.md, COST.md, DEPLOY.md, SCALING.md, with `tests/test_docs.py` checking their figures against stored results (`eval/doc_figures.py`) and their files, commands and flags against the code.
- Free scaling measurement at 1x to 20x (`eval/scaling.py`, `eval/scaling_prompts.py`).
- `eval/answers.py run --entities --ontology`; the entities-and-ontology paid run written, not run (eval/layers-check/README.md).
- 56 free tests.

## 0.14.0 (2026-12-07)
- Stored index (`ojrag index`, `--index-dir`): manifest with SHA-256 per file, parsed files stored by content hash, search features stored per text piece and search-model id; only changed files are parsed and only changed pieces computed; a model change recomputes all; removed files marked, never deleted. docs/FRESHNESS.md.
- Every evidence item names its file's version (SHA-256 prefix); `ojrag ask` prints it.
- The `.ojrag` folder is never read as part of a corpus.
- 51 free tests.

## 0.13.0 (2026-12-07)
- Tool registry: search, search_file, run_sql and load_files, each with typed input and output schemas, checked on every call; the answer pipeline runs them only through the registry (old direct calls removed); `ojrag tools`; each call a trace step. docs/TOOLS.md. 48 free tests.

## 0.12.0 (2026-12-07)
- Ontology layer: starter from structure (code families, column types, attributes, relations, terms), all proposed; reviewed `ontology.json` where experts confirm, reject, label and add synonyms; regenerating never overwrites experts or deletes; `ojrag ontology`, `--ontology`. docs/ONTOLOGY.md. 44 free tests.

## 0.11.0 (2026-12-07)
- Entity resolution: mentions by structure (codes, short text columns, email senders), grouped by normalised spelling; merges only by people in a reviewed file; merge and unmerge appended to a log; `ojrag entities`, `--entities`. docs/ENTITIES.md. 42 free tests.

## 0.10.0 (2026-12-06)
- Database connector (read-only): Postgres, MySQL, SQL Server and SQLite tables into typed tables; statements built by the connector only; read-only session where supported; drivers as optional extras.
- SharePoint connector (read-only): Microsoft Graph with Sites.Selected, delta sync of changed files, deleted files marked removed (never deleted), SHA-256 per file, each file's permissions enforced with governance; `ojrag sync`.
- Sources file (`--sources`), credentials only from environment variables. docs/CONNECTORS.md with the live-test steps for the owner.
- 39 free tests. Not tested against live servers or a live tenant.

## 0.9.0 (2026-12-06)
- Governance (enterprise): business-unit data domains with access rules in a domains file; each question is answered only from files the asking user may read (`--domains`, `--user`); `ojrag domains`; recorded in the trace and audit log without hidden file names. docs/GOVERNANCE.md.
- 32 free tests.

## 0.8.0 (2026-12-06)
- Enterprise edition check published: 42 of 42, 0 invented, nothing deleted; 17 flags (3 real, 14 code-check false alarms).
- Run trace (both editions): a trace file per answer; each step with typed input and output, schema check, sources, tokens, cost and time; a failed schema check stops that step; `ojrag trace <id>` and `--list`. docs/TRACE.md.
- Audit log (enterprise): one hash-chained line per answer; `ojrag audit` and `ojrag audit --verify`.
- Enterprise flags now come from the model review only; code figure-check notes go to the trace.
- 25 free tests.

## 0.7.0 (2026-12-06)
- Two editions (owner's decision): `--edition standard|enterprise` replaces `--config`; standard is the default. docs/EDITIONS.md.
- Enterprise: the standard answer path plus a review that flags doubtful sentences with reasons ("[flag N]" and `review_flags`); nothing is ever deleted.
- Retired: the full configuration, the comparer and every sentence-withdrawal path.
- Evaluation runner: `--system standard|enterprise|baseline`.
- 21 free tests. Enterprise accuracy check declared (eval/EDITIONS-CHECK.md), paid run pending.

## 0.6.1 (2026-12-06)
- Fix 4 development check passed (full and slim 42 of 42, 0 invented, scorer v3); code frozen at freeze-fresh-2.
- Fresh proof 2 (32 unseen questions, 12 new files): slim 32 of 32, full 31 of 32 (one right answer withdrawn by its checker; one number flagged by a scorer limit), baseline 28 of 32. Slim is the configuration kept, by the rule set before the run.
- README rewritten: what it is, the numbered diagram and step table, deployment, embedding (library and command line; HTTP API and chat not built), results failures first.

## 0.6.0 (2026-12-06)
- Security: the table store runs SELECT only, enforced by a SQLite authorizer (PRAGMA, ATTACH and writes refused).
- Ingestion never stops on a bad file (recorded as unreadable with the reason); HTML-only email read; UTF-8 with byte-order mark and cp1252 text read; CSVs that are not tables kept as text; repeated Word table headers and merged titles fixed.
- Column-name check limited to the tables a query reads; comments ignored; on Python 3.12+ SQLite's double-quoted-string mode is off.
- Fix 4: query results carry their table's notes; the checker accepts comparisons and totals worked out from stated facts; slim loads both files for a comparison.
- Scorer v3: stricter derived class, withdrawal line not scored, unknown citation ids are misses, number words split at punctuation, whole-word text matching.
- Table cards built in linear time; strict page pattern; safe resume of a stopped run.
- 22 free tests. Paid development rerun pending the owner's yes.

## 0.5.0 (2026-12-06)
- Fix 3 (eval/FIX-3.md, declared first, owner approved): the code figure check only notes, never deletes; only the model checker withdraws a sentence.
- New slim configuration (router, retrievers, table agent, answerer; no comparer, no checker): `ojrag ask --config slim`, `eval/answers.py run --system slim`.
- 13 free tests. Development-set paid check pending.

## 0.4.1 (2026-12-05)
- Fresh run published as the headline in METRICS.md: multi-agent 24 of 33, baseline 30 of 33, 0 invented numbers each. The fresh proof failed.
- Diagnosis: all 9 multi-agent misses were correct answers withdrawn by the code figure check that fix 2 allowed to delete sentences (eval/fresh_diagnosis.py).
- eval/FIX-3-PROPOSAL.md: proposed fix and test plan. Not built.

## 0.4.0 (2026-12-05)
- Answer run 2 published (all 42 questions): multi-agent 40 of 42, baseline 37 of 42 (official v1 scorer). Test split no longer held out.
- Fix 2 (eval/FIX-2.md, declared first): the answer is built from sentences and a sentence the checker withdraws is left out; scorer v2 reads number words, skips days of the month and list numbers, matches exactly, and reports derived arithmetic apart from invented numbers.
- Scorer v1 tolerance error found and published: run 1 multi-agent was 22 of 26, not 23.
- `eval/answers.py` takes `--questions` and `--corpus`, for the fresh question set.
- Code frozen at tag freeze-fresh-1.
- Fresh question set (33) and fresh corpus (11 files) committed at tag fresh-set-1, before any run.
- docs/INSTALL.md: enterprise install guide.

## 0.3.1 (2026-12-05)
- Answer run 1 published in METRICS.md: multi-agent 23 of 26, baseline 24 of 26, 0 invented numbers each, $2.22.
- Fix 1 (declared first in eval/FIX-1.md): SQL columns use the printed header names and the card lists them exactly; a query naming an unknown column is refused instead of SQLite returning the name as text; the answerer may add or count stated values when asked, still never fills in or converts.
- Free checks for fix 1 pass (eval/fix1_check.py); retrieval rerun, changes listed in METRICS.md. Paid rerun not run.

## 0.3.0 (2026-12-05)
- Agents built on the Anthropic API with structured outputs: router, retrievers, table agent (one read-only SQL, one retry on error), comparer, answerer with evidence ids, checker (code figure check, then a model check).
- Plain single-agent baseline for comparison.
- `ojrag` command: files, search, tables, sql, ask (with --dry-run and --json).
- Answer scorer and free cost estimate (`eval/answers.py`); 9 free tests (`tests/`).
- Packaging (setup.py), MIT LICENSE, README install guide, checked from a clean clone.
- Not run: any model call. Answer-level metrics are not measured.

## 0.2.0 (2026-12-05)
- Ingestion for PDF (scanned pages stored as unreadable), Word (sections and tables), email (own text and quoted text apart), contract text, Excel and CSV (merged cells expanded, one- or two-row headers, section and note rows found by layout).
- Table store in SQLite: typed columns, printed text and cell address per value.
- Chunking strategies A (fixed), B (structure), C (parent-child), D (contextual header), and the plain baseline.
- Search: BM25, TF-IDF vector over words and letter groups, reciprocal rank fusion, free rerank on exact codes and figures.
- Free retrieval run on the 42 questions: METRICS.md. Table cards now carry a value index (ARCHITECTURE.md section 6).
- Not built: router, table agent, comparer, answerer, checker (they need a model).

## 0.1.0 (2026-12-05, design only)
- ARCHITECTURE.md, test corpus of 20 files in 9 source folders, 42 questions committed before any run.
