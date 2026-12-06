# OJ RAG

Multi-agent retrieval over messy company files: PDFs, scans, Word, spreadsheets with merged headers,
CSVs and emails, spread across many folders. Tables are answered by querying them, not by reading
chunks of them. Every answer cites its file and page or cell. When the files do not hold the answer,
it says "Not on file".

Status: 0.4.0. **The fresh proof failed:** on 33 unseen questions the multi-agent system answered 24
correctly and the plain single-agent baseline 30, both with 0 invented numbers. All 9 multi-agent misses were
right answers that its own checker deleted; a fix is proposed, not built. On the 42 development questions
(used to fix the system, so not a clean test) it answered 40 against 37. See [METRICS.md](METRICS.md) and
[STATUS.md](STATUS.md) before you depend on it.

**Installing for a team or company: [docs/INSTALL.md](docs/INSTALL.md)** (requirements, offline install,
key and model, what leaves your machine, security limits, troubleshooting).

- [ARCHITECTURE.md](ARCHITECTURE.md): how it works
- [docs/DESIGN-CHOICES.md](docs/DESIGN-CHOICES.md): why, in plain words
- [corpus/SOURCES.md](corpus/SOURCES.md): the test files and their licences
- [eval/README.md](eval/README.md): the 42 questions and how answers are scored

## Install

You need Python 3.9 or newer for search, tables and SQL. Answering with Claude needs Python 3.10 or
newer, because the current Anthropic SDK requires it.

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
.venv/bin/pip install .
```

That installs three readers (`pypdf`, `openpyxl`, `python-docx`) and the `ojrag` command. To answer
questions with Claude as well:

```bash
.venv/bin/pip install ".[model]"
```

```bash
export ANTHROPIC_API_KEY=your-key
```

Checked on 2026-12-05: a clean clone on macOS, Python 3.9.6 (readers already present), ran install,
`files`, `search`, `tables`, `sql` and `ask --dry-run`; the install with `[model]` on Python 3.12.8 ran
the two paid answer runs through the same pipeline `ask` uses.

## Use

Point `--corpus` at any folder. Every PDF, DOCX, XLSX, CSV, EML and TXT under it is read.

```bash
.venv/bin/ojrag files --corpus corpus/sources
```

Lists what was read, how many tables were found, and which scanned pages could not be read.

```bash
.venv/bin/ojrag search --corpus corpus/sources "lock nut BW-1005 price"
```

Shows the top chunks and tables with their file and page. Free, no model.

```bash
.venv/bin/ojrag tables --corpus corpus/sources
```

Shows each table's name, columns and types. SQL column names are the headers exactly as printed. Every
column C has `C` (typed value), `C__text` (as printed) and `C__cell` (address). A query that names a
column that does not exist is refused.

```bash
.venv/bin/ojrag sql --corpus corpus/sources 'SELECT "Country", "Value (GBP) / Net", "Value (GBP) / Net__cell" FROM "t2_daily_sales_2009_12_01_by_country"'
```

Runs a query. Only SELECT runs: SQLite itself refuses writes, PRAGMA and ATTACH.

```bash
.venv/bin/ojrag ask --corpus corpus/sources "Across every source, what is the lowest price for BW-1005?"
```

Runs the router, retrievers, table agent, comparer, answerer and checker, then prints the answer, its
sources, the token count, the cost and the time. Add `--config slim` to skip the comparer and checker,
`--dry-run` to see each agent's prompt size with nothing sent, or `--json` for the full trace. The default model is `claude-opus-5-5`; set another with
`--model` or `OJRAG_MODEL`.

## Check it yourself

```bash
python3 -m unittest discover -s tests
```

Twenty-two free checks, among them: every file read, scans flagged, merged headers joined, "TBD" kept as not a number, an
exact sum, the store is read-only, unknown column names refused, the figure check, a withdrawn statement is
left out of the answer, a code figure-check miss never removes a sentence, the slim configuration calls no
comparer or checker, a dry run sends nothing, and the scorer gives the key's own answers full marks.

```bash
python3 eval/retrieval.py runs/my-run
```

Repeats the free retrieval measurement in METRICS.md. Results are the same on every run (no randomness).

## Your data and your key

Search, tables and SQL run on your machine and send nothing anywhere. `ask` sends the question and the
retrieved text to the Anthropic API under your key. There are no user accounts, no access control and no
audit log: put it behind your own controls. The index is rebuilt in memory on every command, which is
fast for hundreds of files and untested beyond that.

## Licence

MIT. The test corpus mixes MIT files and a slice of UCI Online Retail II (CC BY 4.0); see
corpus/SOURCES.md. Private repository until the owner says publish. Contact: hello@openjetty.ai
