# Question set

`questions.jsonl`, 42 questions, written and committed on 2026-12-05 before any system run.
Each answer was read from the corpus files by hand; the retail figures were computed from
`corpus/sources/erp/online-retail-2009-12-01.csv` with Python `Decimal`.

| Type | Count | What it tests |
|---|---|---|
| single_doc | 8 | one fact in one file (PDF, contract, Word, email) |
| excel | 9 | values in sheets and CSVs, sums and counts over 3,223 rows, units on a notes sheet, a per-case price |
| join | 7 | the answer needs two or more sources (list plus email, contract plus email, policy plus contracts) |
| compare | 8 | what changed between versions, or where two files disagree |
| absent | 10 | the answer is not in the corpus (TBD, blank, "-", scanned page, no such file or date) |

Fields: `values` holds the typed figures the answer must contain (value, unit, basis); `evidence`
holds the file and the page, sheet cell, row or section that holds each figure; `absent: true` means
the only correct answer is "not on file". `split` is fixed: chunking knobs are tuned on `tune` (16),
every reported figure is on `test` (26).

Scoring rules (code, no model judge): a number matches when equal after unit is checked (money to the
cent); a text value matches when it appears in the answer, case ignored. An answer is correct only when
every value matches and no figure outside the evidence appears. On `absent` questions, correct means the
answer says "not on file" and states no figure for the thing asked.
