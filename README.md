# OJ RAG

**Ask questions of a company's own files and get answers that cite the exact page or spreadsheet cell, or
"Not on file" when the files do not say.** OJ RAG reads the messy mix a business really has: PDF contracts,
Word policies, spreadsheets with merged headings and subtotal rows, CSV exports, emails with quoted replies,
and scans. It answers from text by searching it, and from tables by querying them, so a total over thousands
of rows is exact.

Open source (MIT) from OpenJetty. Version 0.15.0. Private repository until the owner says publish.

## Results, failures first

Every figure below is measured and committed with its run log. Details: [METRICS.md](METRICS.md).

| Test | What happened |
|---|---|
| Fresh proof 1 (33 unseen questions, 2026-12-05) | **Failed.** Multi-agent 24 of 33, plain baseline 30 of 33. All 9 misses were right answers that the system's own checker deleted. Fixed in fix 3 |
| Fix 3 development check | **Failed** its declared mark (40 of 42 against 41): the checker still removed two right answers, and slim did not load both documents for comparisons. Fixed in fix 4 |
| Fix 4 development check (42 questions, used to build the fixes) | Passed: full and slim 42 of 42, 0 invented numbers |
| **Fresh proof 2** (32 unseen questions on 12 new files, 2026-12-06) | **Slim (now the standard edition) 32 of 32**, 0 invented numbers, "not on file" on 6 of 6 absent questions, $0.038 per question. Full 31 of 32 (its checker withdrew a right "not on file" answer; one number flagged by a scorer limit). Plain baseline 28 of 32: it missed all four sums and counts over tables |

What this does not prove yet: the question sets are small (32 to 42); most test files are made up for testing
(one dataset is real, UCI Online Retail II); scanned pages are not read (no OCR); it has run on one machine.

## What it does today, and what it does not

| Works today | Not built yet |
|---|---|
| Reads PDF, Word, Excel, CSV, email (.eml) and text from a folder; a file that cannot be read is listed, never silently dropped | Reading scanned pages (OCR) |
| Spreadsheets and CSVs become typed tables; questions about them become read-only SQL | Google Drive and mailbox connectors |
| Connectors (read-only): Postgres, MySQL, SQL Server and SQLite tables; SharePoint document libraries with delta sync and each file's permissions (docs/CONNECTORS.md) | Connectors tested against a live database server or a live Microsoft 365 tenant |
| Every answer cites file and page, sheet and cell, or section; "Not on file" when absent | An HTTP API and a chat screen |
| Command line (`ojrag`) and a Python library | A local or open model (sovereign mode); Amazon Bedrock and Google Vertex clients |
| Cost, tokens and time recorded for every answer; a run trace per answer with a schema check on every model output (`ojrag trace`) | Logging people in (the calling application says who is asking) |
| Enterprise edition: a hash-chained audit log of every answer (`ojrag audit --verify`); business-unit data domains with access rules (`--domains`) | |
| Runs on your own machine or server; only the model call leaves it | |
| A stored index that re-reads only changed files and re-indexes only changed text, with each answer naming the file version it used (docs/FRESHNESS.md) | |

## How it works

This is the **standard edition**, the answer path kept after fresh proof 2. Steps 1 to 4 run when a folder
is read; steps 5 to 10 run for each question.

```
  folder of files
        |
  [1] read each file ---> [2] cut text into labelled chunks ---> [4] search index (keyword + vector)
        |                                                                 |
        +-----------> [3] tables into SQLite (typed, SELECT only)         |
                                   |                                      |
  question ---> [5] router: plan -----------------------------+           |
                     |                                         |           |
                     +--> [6] search: chunks for each part <---|-----------+
                     +--> [7] table agent: one SQL query --> rows + cells + table notes
                     +--> [8] comparison: both versions loaded whole
                                   |
                     [9] answerer: sentences, each citing its evidence
                                   |
                     [10] answer + sources + cost + trace
```

| Step | What happens | Component | Store | Model |
|---|---|---|---|---|
| 1 | Each file is read; every piece keeps its file, page, sheet and cell; unreadable files and scanned pages are recorded | `ojrag/ingest.py` | memory | none |
| 2 | Text is cut into chunks of up to 100 words, each labelled with the document's title, version line and place (the strategy that measured best) | `ojrag/chunk.py` | memory | none |
| 3 | Tables become SQLite tables with typed columns, the printed text and the cell address of every value; only SELECT may run | `ojrag/tables.py` | SQLite in memory | none |
| 4 | A keyword index (BM25) and a vector index (TF-IDF over words and letter groups) | `ojrag/search.py` | memory | none |
| 5 | The router splits the question into parts, marks which need tables, and names files to compare | `ojrag/agents.py` | none | `claude-opus-5-5`, low effort |
| 6 | Hybrid search with rerank picks the 5 best chunks per part, plus 2 from each file the router named | `ojrag/search.py` | index | none |
| 7 | The table agent writes one SELECT; it runs on the store; the rows come back with their cells and the table's notes | `ojrag/agents.py`, `ojrag/tables.py` | SQLite | `claude-opus-5-5`, low effort |
| 8 | When two versions are compared, both are loaded whole | `ojrag/agents.py` | memory | none |
| 9 | The answerer writes sentences; each lists its figures and the evidence it rests on; missing or unreadable values are answered "Not on file" | `ojrag/agents.py` | none | `claude-opus-5-5`, medium effort |
| 10 | The answer, its sources, tokens, cost and the full trace are returned | `ojrag/cli.py` | none | none |

Full design and reasons: [ARCHITECTURE.md](ARCHITECTURE.md) and [docs/DESIGN-CHOICES.md](docs/DESIGN-CHOICES.md).

## Two editions

| Edition | What it does | For whom |
|---|---|---|
| **Standard** (default) | Steps 1 to 10 above: the most accurate path measured (fresh proof 2: 32 of 32) | Teams that want accurate, cited answers at the lowest cost ($0.038 a question) |
| **Enterprise** | The same answers, plus a review after step 9: a doubtful sentence keeps its text and is marked "[flag N]" with its reason; nothing is ever deleted. Plus a hash-chained audit log of every answer, business-unit data domains (each question sees only the files the asking user may read), and SharePoint file permissions enforced alongside them. A local model joins this edition when it is built | Companies that must review, audit and govern what the system said |

Enterprise adds checks without removing answers, so it should be exactly as accurate as standard. Measured
on the 42 development questions: 42 of 42, the same as standard, with nothing deleted from any answer (run
`editions-1`, $0.062 a question). Not yet measured on a fresh set. Details:
[docs/EDITIONS.md](docs/EDITIONS.md). (The earlier "full" configuration, whose checker deleted sentences, is
retired; enterprise replaces it.)

## Deploying it in a company

**On your own servers or cloud.** OJ RAG is a Python package with no service of its own to host. Install it
on any machine or container with Python 3.10 or newer, next to the files. Steps, offline install, security
limits and troubleshooting: [docs/INSTALL.md](docs/INSTALL.md).

**With your own key.** Answers use the Anthropic API under your organisation's key
(`ANTHROPIC_API_KEY`); the files stay on your machine. What is sent: the question, the file list, the table
descriptions and the retrieved text ([docs/INSTALL.md](docs/INSTALL.md), "What leaves your machine").
Choose the model with `--model` or `OJRAG_MODEL`. A local or open model is not supported yet.

**Your sources.** A folder (`--corpus`), plus read-only connectors listed in a sources file (`--sources`):
company databases (Postgres, MySQL, SQL Server, SQLite) and SharePoint sites through Microsoft Graph with the
Sites.Selected permission, fetching only changed files and keeping each file's permissions for governance.
Both are tested with free tests (a real SQLite file, recorded database statements, stand-in Graph responses);
neither has been run against a live server or tenant yet. Details and the steps for a live SharePoint test:
[docs/CONNECTORS.md](docs/CONNECTORS.md).

## Using it from your own applications

**Python library** (works today):

```python
from ojrag.agents import Corpus, ask

corpus = Corpus("/path/to/your/files")                     # read once
result = ask(corpus, "What is our notice period with Thornbury?")   # standard edition
# ask(corpus, question, edition="enterprise") adds result["answer"]["review_flags"]
print(result["answer"]["answer"])                          # the answer with [e1]-style citations
print(result["evidence"])                                  # each cited item: file, page or cell, text
print(result["totals"])                                    # calls, tokens, cost in USD
```

**Command line** (works today): `ojrag ask --corpus <folder> "<question>"` (add `--edition enterprise` for
the review), with `--json` for
the full trace, so any script or scheduler can call it.

**HTTP API and chat screen:** not built yet. An application can call the Python library or the command line
today.

## Install and first run

```bash
git clone https://github.com/ajayjetty/oj-rag.git
```

```bash
cd oj-rag
```

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install ".[model]"
```

```bash
export ANTHROPIC_API_KEY=your-key
```

```bash
.venv/bin/ojrag ask --corpus corpus/sources "What is the price of the anchor bolt QH-0104?"
```

About $0.04 a question on `claude-opus-5-5`. Leave out `[model]` and the key to use only the free commands:
`files` (what was read), `search`, `tables` and `sql` (read-only), and `ask --dry-run`.

Checked: install with `[model]` on Python 3.12.8 (macOS); the free commands from a clean clone on Python
3.9.6; Linux and Windows not checked.

## Check it yourself

```bash
python3 -m unittest discover -s tests
```

56 free checks (no key, no network), including checks that every figure, file, command and flag the documents name matches the stored results and the code, among them: every test file is read; bad files never stop the rest;
SELECT is the only statement the store runs; merged headers are joined; "TBD" stays "not a number"; sums are
exact; the scorer gives the answer key full marks.

```bash
python3 eval/retrieval.py runs/my-run
```

Repeats the free search measurement in METRICS.md; results are identical on every run.

## Documents

| File | What it holds |
|---|---|
| [METRICS.md](METRICS.md) | Every measured result, failures first |
| [ARCHITECTURE.md](ARCHITECTURE.md) | The design in detail |
| [docs/EDITIONS.md](docs/EDITIONS.md) | Standard and enterprise: what each does and who it is for |
| [docs/TRACE.md](docs/TRACE.md) | How to read the run trace and the audit log |
| [docs/GOVERNANCE.md](docs/GOVERNANCE.md) | Data domains, access rules, what is recorded, limits |
| [docs/ENTITIES.md](docs/ENTITIES.md) | Entity resolution: one entity per supplier, product or customer across files; merges logged and reversible |
| [docs/ONTOLOGY.md](docs/ONTOLOGY.md) | The business's terms: a starter from the files, corrected by experts; when it is needed |
| [docs/TOOLS.md](docs/TOOLS.md) | The tool registry: every action a model's output can cause, with typed inputs and outputs |
| [docs/FRESHNESS.md](docs/FRESHNESS.md) | The stored index: only changed files and text re-read; file versions in answers |
| [docs/CONNECTORS.md](docs/CONNECTORS.md) | Database and SharePoint connectors, how they stay read-only, live-test steps |
| [docs/INSTALL.md](docs/INSTALL.md) | Installing for a team or company |
| [docs/DEPLOY.md](docs/DEPLOY.md) | What runs where; own server, own key; sovereign mode (not built) |
| [docs/LAYERS.md](docs/LAYERS.md) | Every layer of the enterprise standard: how, why, what was rejected |
| [docs/EVALUATION.md](docs/EVALUATION.md) | Golden sets, the rules, every test, results with failures first |
| [docs/COST.md](docs/COST.md) | Measured cost per question and per step, and what cuts it |
| [docs/SCALING.md](docs/SCALING.md) | Measured growth at 1x to 20x, and what breaks first |
| [docs/DESIGN-CHOICES.md](docs/DESIGN-CHOICES.md) | Why each choice, in plain words |
| [docs/CODE-REVIEW-2026-12-06.md](docs/CODE-REVIEW-2026-12-06.md) | The whole-repository review and its fixes |
| [eval/README.md](eval/README.md), [eval/fresh2/README.md](eval/fresh2/README.md) | The question sets and how they were made |
| [corpus/SOURCES.md](corpus/SOURCES.md) | Test files and their licences |
| [CHANGELOG.md](CHANGELOG.md), [STATUS.md](STATUS.md) | Version history and where things stand |


## Learn more

On openjetty.ai, by Ajay Jetty:

- [How OJ RAG works: architecture, recorded answers and every result](https://www.openjetty.ai/multi-agent-rag)

Blog posts:

- [How I built OJ RAG: a failed test, four fixes, then 32 of 32](https://www.openjetty.ai/blog/how-oj-rag-was-built-multi-agent-rag)
- [OJ RAG, layer 1: reading messy files and the chunking strategy that won](https://www.openjetty.ai/blog/oj-rag-ingestion-and-chunking)
- [OJ RAG, layer 3: the table agent, and why sums need SQL](https://www.openjetty.ai/blog/oj-rag-table-agent-typed-storage)
- [OJ RAG, layer 5: guardrails that flag instead of delete, and a trace for every answer](https://www.openjetty.ai/blog/oj-rag-guardrails-and-run-trace)

## Licence and contact

MIT. The test corpus mixes MIT files and slices of UCI Online Retail II (CC BY 4.0); see corpus/SOURCES.md.
Contact: hello@openjetty.ai
