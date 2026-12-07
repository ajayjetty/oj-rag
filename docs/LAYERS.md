# Layers

Each layer of the OpenJetty enterprise standard: how OJ RAG does it, why, what was rejected, and where it is
documented. "Not built" means not built.

| # | Layer | How OJ RAG does it | Why | Rejected | Document |
|---|---|---|---|---|---|
| 1 | Ingestion | PDF, Word, Excel, CSV, email and text readers; each piece keeps file, page, sheet and cell; a file that cannot be read is recorded as unreadable, never dropped; scanned pages are flagged unreadable (no OCR) | Answers must cite where a figure came from | Guessing scanned content | ARCHITECTURE.md, docs/INSTALL.md |
| 2 | Chunking | Text cut into chunks of up to 100 words, each labelled with the document title, version line and place | Measured best of four strategies (METRICS.md) | Fixed-size chunks without labels; parent-child chunks | METRICS.md |
| 3 | Storage and persistence | Stored index of parsed files and search features, by content hash; nothing deleted, removed files marked | Re-reading only what changed | Binary formats (JSON only) | docs/FRESHNESS.md |
| 4 | Typed persistence | Tables become SQLite tables with typed columns, the printed text and the cell address of every value; "TBD" stays "not a number" | Exact sums over whole tables, with cells cited | Chunking tables into text | ARCHITECTURE.md |
| 5 | Entity resolution | Mentions found by structure (codes, short text columns, email senders); merges proposed by code, confirmed by people, logged and reversible | One supplier or product across files | Code merging different spellings on its own | docs/ENTITIES.md |
| 6 | Ontology | A starter from structure, all proposed; experts confirm, label and add synonyms in a reviewed file | The business's own terms | A model-written ontology without review | docs/ONTOLOGY.md |
| 7 | Tool registry | Four typed tools (search, search_file, run_sql, load_files), checked on every call; nothing else runs | Every action a model can cause is listed and checked | Letting a model call arbitrary functions | docs/TOOLS.md |
| 8 | Search vs retrieval | Search: keyword (BM25) plus vector (TF-IDF over words and letter groups), fused by rank, reranked on exact codes and figures. Retrieval: the router's plan picks which searches run and which evidence goes to the answerer | Keyword finds codes, vectors find meaning. Hybrid with rerank was chosen on the tune questions; vector alone scored higher on the test questions, and both are published (METRICS.md) | Keyword-only search (lowest recall measured); neural embeddings not measured | METRICS.md |
| 9 | Freshness | SHA-256 per file and per text piece; only changed files parsed and changed pieces re-indexed; a search-model change rebuilds all; answers name the file version | Large corpora change a little at a time | Full rebuild on every change | docs/FRESHNESS.md |
| 10 | Orchestration | Router, search, table agent, answerer (standard); plus a review that flags (enterprise) | Measured: this path scored 32 of 32 on fresh proof 2 | A comparer agent and a checker that deleted sentences (retired after they cost right answers) | docs/EDITIONS.md |
| 11 | Guardrails | "Not on file" when absent; every figure cited; a code figure check that only notes; a model review that flags with a reason; SELECT-only store; schema check on every model output | No invented values; nothing removed silently | Deleting sentences the checker doubts | docs/TRACE.md, docs/EDITIONS.md |
| 12 | Governance and data mesh | Business-unit domains with reader groups, enforced before search and SQL; SharePoint file permissions enforced with them; hash-chained audit log | Each unit owns its data; every answer is auditable | Filtering after the model has seen the files | docs/GOVERNANCE.md, docs/TRACE.md |
| 13 | Cost | Cost, tokens and time recorded per answer; the standard edition is the cheaper accurate path | Cost per answer is visible | Not built: cheaper model first, prompt caching | docs/COST.md |
| 14 | Sovereign deployment | Runs on your own servers with your own key; only the model call leaves the machine | Data stays with the company | Not built: a local or open model | docs/DEPLOY.md |
| | Run trace | A trace file per answer; typed input and output per step; schema check per step; `ojrag trace` | Every answer can be inspected | | docs/TRACE.md |
| | Connectors | Read-only database (Postgres, MySQL, SQL Server, SQLite) and SharePoint (Graph, Sites.Selected, delta, file permissions); free tests only | Data in many places | Writing to sources | docs/CONNECTORS.md |
