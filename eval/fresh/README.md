# Fresh question set (final proof)

Written on 2026-12-05 **after** the code was frozen at tag `freeze-fresh-1` (commit 6dbca78), and committed
before any run of the system on these files. Nothing in the code, prompts or scorer changes between the tag
and the fresh run; if anything has to change, the fresh run is reported as not clean.

The system has never read these files: they are new, in a different setting (IT vendors and spend) from the
first corpus (hardware suppliers).

## Files (`corpus/fresh/sources/`, built by `corpus/fresh/make_fresh.py`, no download)

| Folder | Files | Origin |
|---|---|---|
| contracts | hosting agreement (2-page PDF) and its amendment (PDF) | made up for this test |
| scans | a vendor quote that is only a picture of text (no text layer) | made up |
| finance | spend workbook with merged two-row headers, section rows, subtotal rows, "n/a"; vendor invoice CSV with "TBC" and blanks | made up |
| email | a service credit claim with a quoted reply, a renewal price written in words, a forwarded dispute | made up |
| policies | IT procurement standard (Word, with a table) | made up |
| notes | steering group minutes (text) | made up |
| erp | 1,361 order lines dated 2011-03-01 | UCI Online Retail II, CC BY 4.0, Chen (2012), doi:10.24432/C5CG6D |

## Questions (`questions.jsonl`, 33)

| Type | Count |
|---|---|
| single_doc | 6 |
| excel (sheets, CSV, sums over 1,361 rows) | 9 |
| join (two or more files) | 6 |
| compare (versions, periods) | 5 |
| absent (answer not in the files, including the scanned quote) | 7 |

Scored with scorer v2 (eval/FIX-2.md). The key's own answers score 33 of 33 with 0 invented numbers under v2
(checked before committing).

## Run

```bash
python3 eval/answers.py run --system multi --questions eval/fresh/questions.jsonl --corpus corpus/fresh/sources --split all --out runs/fresh-1
```

```bash
python3 eval/answers.py run --system baseline --questions eval/fresh/questions.jsonl --corpus corpus/fresh/sources --split all --out runs/fresh-1
```

```bash
python3 eval/answers.py score --out runs/fresh-1 --scorer v2 --questions eval/fresh/questions.jsonl
```
