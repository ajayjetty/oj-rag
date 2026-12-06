# Installing OJ RAG in a company

This guide is for the person who installs and runs OJ RAG for a team. Each step says whether it was checked,
and on what.

## 1. What you need

| Need | Detail |
|---|---|
| Operating system | macOS or Linux. Checked on macOS (Darwin 25.5). Linux and Windows not checked |
| Python | 3.9 or newer for reading files, search, tables and SQL. **3.10 or newer to answer with Claude** (the Anthropic SDK requires it). Answer runs so far used Python 3.12.8 |
| Packages | `pypdf`, `openpyxl`, `python-docx`; plus `anthropic` to answer. Versions used in the answer runs: pypdf 7.2.0, openpyxl 3.1.5, python-docx 1.2.0, anthropic 2.17.0 |
| Network | None for search, tables and SQL. To answer: outbound HTTPS to the Anthropic API |
| Key | An Anthropic API key, only to answer |
| Memory and disk | Small. Reading the 20-file test folder takes about 0.1 s and the index lives in memory. Folders of thousands of files have not been tried |

## 2. Install (connected machine)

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

Leave out `[model]` if you only need search, tables and SQL.

Checked: this exact install (with `[model]`) on macOS with Python 3.12.8, for version 0.3.0. Without
`[model]`, a clean clone was checked on Python 3.9.6, with the three reader packages already present.

## 3. Install with no internet access (air-gapped)

On a connected machine with the same operating system and Python version:

```bash
.venv/bin/pip download -d wheelhouse ".[model]"
```

Copy the repository folder and `wheelhouse/` to the closed machine, then:

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install --no-index --find-links wheelhouse ".[model]"
```

Not checked here. These are standard pip commands; run section 5 afterwards to confirm the install works.

## 4. Key and model

```bash
export ANTHROPIC_API_KEY=your-key
```

- The key is read from the environment by the Anthropic SDK. OJ RAG never writes it to disk or logs it.
- The default model is `claude-opus-5-5`. Choose another per run with `--model`, or for every run with
  `OJRAG_MODEL`.
- If your network needs a proxy to reach the Anthropic API, configure it for the Anthropic SDK; OJ RAG does
  not set one.

Measured cost on `claude-opus-5-5` (METRICS.md, run 2, 42 questions): $0.068 per question for the
multi-agent system, $0.024 for the single-agent baseline; 14.5 s and 6.7 s per question.

## 5. Check the install

```bash
.venv/bin/python -m unittest discover -s tests
```

Expect `Ran 25 tests ... OK`. Free, no key, no network. Checked on Python 3.9.6 and 3.12.8.

```bash
.venv/bin/ojrag files --corpus corpus/sources
```

Expect 20 files read, and two pages listed as unreadable (the test scans).

```bash
.venv/bin/ojrag ask --corpus corpus/sources "What is the price of the anchor bolt QH-0104?" --dry-run
```

Shows each agent's prompt size. Nothing is sent.

```bash
.venv/bin/ojrag ask --corpus corpus/sources "What is the price of the anchor bolt QH-0104?"
```

One real question, about $0.07 on `claude-opus-5-5`. Expect "Not on file", with the sheet's "TBD" and
Quorrin's email cited.

## 6. Use it on your own files

Point `--corpus` at a folder. Every PDF, DOCX, XLSX, CSV, EML and TXT under it is read on each command.

```bash
.venv/bin/ojrag files --corpus /path/to/your/folder
```

Check this list first: it shows which files became tables, and which pages could not be read.

What it does not read yet: scanned pages (no OCR; they are listed as unreadable and answered "not on file"),
old `.xls` and `.doc` files, images, password-protected files. Convert those first, or expect "not on file"
for what is in them.

## 7. What leaves your machine

- `files`, `search`, `tables`, `sql`, `--dry-run`: nothing.
- Written to disk by `ask`, on your machine: a run trace per answer in `./.ojrag/traces/` (it holds the
  question, the retrieved text and the model outputs) and, in the enterprise edition, the audit log
  `./.ojrag/audit.jsonl`. Keep `.ojrag/` as private as the files themselves (docs/TRACE.md).
- `ask`: the question, the file catalogue (file names and first lines), the table cards (column names and the
  distinct values of short text columns), the retrieved text and the query results go to the Anthropic API
  under your key. Read Anthropic's data terms for your account before sending confidential files.

## 8. Security limits

- Only SELECT runs on the table store: a SQLite authorizer refuses writes, PRAGMA and ATTACH, whatever
  the query says. A query naming a column that is not in the tables it reads is refused.
- A file that cannot be read never stops the others: `ojrag files` lists it as unreadable, with the reason.
- There are no user accounts, no access control and no audit log. Anyone who can run the command can read
  every file in the folder through it. Put it behind your own access controls.
- Every answer cites its sources; the enterprise edition also flags sentences its review doubts. Read
  the cited source before acting on a figure.

## 9. Upgrade and remove

```bash
git pull
```

```bash
.venv/bin/pip install ".[model]"
```

To remove it, delete the `.venv` folder and the repository folder. OJ RAG keeps nothing elsewhere. The
evaluation scripts write only under `runs/`.

## 10. Troubleshooting

| What you see | Cause | What to do |
|---|---|---|
| `Answering needs the Anthropic SDK` | `[model]` not installed | `pip install ".[model]"` on Python 3.10+ |
| pip cannot find `anthropic` on Python 3.9 | The current SDK needs 3.10+ | Use Python 3.10 or newer |
| A table question says "not on file" | The sheet was not read as a table | Run `ojrag tables` and check the columns; header rows that are not one or two rows deep are not detected |
| A scanned page's content is never found | No OCR | Run OCR on the file first |
| `unknown quoted name(s)` in a trace | The table agent named a column that does not exist | The agent retries once with the error; if it still fails, the answer says what is missing |
