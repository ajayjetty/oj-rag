# Code review, 2026-12-06 (whole repository)

An independent read-only review of the whole repository (no file changed, no paid call). Findings marked
"confirmed" were reproduced with a small local script; the others are from reading. The 13 free tests pass
and cover none of these. Status of each fix is tracked here.

| # | Severity | Where | Finding | Confirmed | Fix | Status |
|---|---|---|---|---|---|---|
| 1 | Security | ojrag/agents.py (Corpus, run_sql) | `PRAGMA query_only` can be switched off by a query, and `ATTACH` can read another database file. The SQL comes from the model, which reads untrusted document text | Yes | SQLite authorizer allowing only SELECT, READ and FUNCTION; refuse everything else | Fixed (fix 4) |
| 2 | Wrong data | ojrag/tables.py (unknown_identifiers) | A column name that exists in another table passes the check and comes back as text; an apostrophe in a comment hides the rest of the query | Yes | Check names against the tables the query names; remove comments first; on Python 3.12+ also turn off SQLite's double-quoted-string mode | Fixed (fix 4) |
| 3 | Wrong data | ojrag/ingest.py (read_docx) | Repeated header names in a Word table overwrite each other's values | Yes | Same header de-duplication as sheets | Fixed (fix 4) |
| 4 | Scoring | eval/answers.py (derived) | Scorer v2 calls a number "derived" if it equals any sum, difference, product or quotient of any two evidence numbers; small invented numbers can hide there | Yes | Count a number as derived only when the answer cites both operands; keep reporting flagged numbers in full | Fixed (scorer v3) |
| 5 | Scoring | eval/answers.py (citations) | Citations to evidence ids that do not exist are dropped, which raises citation precision | Yes | Count them as misses; drop them in finish_answer | Fixed (scorer v3) |
| 6 | Citations | ojrag/agents.py (comparer evidence) | Compare evidence builds addresses by hand: Excel notes get no sheet, Word top sections get no heading | Reading | Use the shared address function | Fixed (fix 4) |
| 7 | Scoring | eval/answers.py, agents._table_file | SQL results are matched by file only; an unknown table name is used as the file name | Reading | Keep the table's sheet in the evidence address | Fixed (fix 4): SQL evidence keeps its tables' file and sheet |
| 8 | Lost files | ojrag/ingest.py (read_csv) | A CSV with no header row, a numeric header or no numbers is dropped silently | Yes | Fall back to prose, as sheets already do | Fixed (fix 4) |
| 9 | Wrong data | ojrag/ingest.py (build_table) | A merged title right above the header is joined into every column name | Yes | Count a merged range as one cell in that test | Fixed (fix 4) |
| 10 | Crashes | ojrag/ingest.py | One bad file stops the whole corpus: HTML-only email, cp1252 CSV or text, corrupt PDF, empty Word table; a byte-order mark lands in the first column name | Yes | Catch per file and record it as unreadable; read html part; utf-8-sig then cp1252; skip empty tables | Fixed (fix 4) |
| 11 | Crash | eval/retrieval.py (pages) | A PDF location not written as "p2" raises an error | Yes | Strict pattern, no match means file-level | Fixed (fix 4) |
| 12 | Scale | ojrag/tables.py (card) | Building a table card is quadratic in distinct values (about 25 s per 100,000-row table) | Yes | Set-based collection, stop past 200 | Fixed (fix 4) |
| 13 | Display | ojrag/agents.py (finish_answer) | Out-of-range ids from the checker are counted as withdrawn | Yes | Keep only ids in range | Fixed (fix 4) |
| 14 | Scoring | eval/answers.py (word numbers) | "one, two or three" is summed into 3; "one" as a pronoun counts as 1 | Yes | Stop a run of number words at punctuation | Fixed (scorer v3) |
| 15 | Small | several | Text key values match as substrings; a half-written last line breaks a resumed run; docstrings out of date; hybrid+rerank caps results at 20; fix1_check hardcodes a table name; fresh_diagnosis "model_only" now equals "as_run" | Reading | One by one | Fixed except two: fix1_check names a table that exists; fresh_diagnosis is a one-off diagnosis script, kept as run |

## Effect on published figures

Finding 4 and 14 affect how scorer v2 classed numbers in runs already published. Every number v2 classed as
"derived" in the fresh run and the fix 3 development check was read by hand (METRICS.md): each is real
arithmetic on stated values (line totals, differences) or a count such as "5 statements withdrawn". None is
a made-up fact, so the published "0 invented numbers" stands for those runs. The scorer is fixed before any
new question set is scored.
