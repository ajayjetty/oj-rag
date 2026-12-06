# Fresh question set 2 (final proof after fix 4)

Written on 2026-12-06 **after** the code was frozen at tag `freeze-fresh-2` (commit 8b5fc68), which came after
the fix 4 development check passed, and committed at tag `fresh-set-2` before any run of the system on these
files. Nothing in the code, prompts or scorer changes between the freeze and the fresh run; if anything has to
change, the run is reported as not clean. fresh-set-1 is spent and is not used.

A third setting the system has never read: a freight company's fleet files (the first corpus was hardware
suppliers, fresh-set-1 was IT vendors).

## Files (`corpus/fresh2/sources/`, built by `corpus/fresh2/make_fresh2.py`, no download)

| Folder | Files | Origin |
|---|---|---|
| contracts | van lease (2-page PDF) and its variation (PDF) | made up |
| scans | a fuel price notice that is only a picture of text | made up |
| finance | cost workbook with merged two-row header, section and subtotal rows, "pending", plus a second table sheet (mileage per van); fuel card CSV with a negative refund, a blank and "pending" | made up |
| email | an excess mileage charge, an insurance renewal written in words, a forwarded damage report | made up |
| policies | driver handbook v1.0 and v2.0 (Word, each with a table) | made up |
| notes | operations review minutes (text) | made up |
| erp | 1,568 order lines dated 2010-06-15 | UCI Online Retail II, CC BY 4.0, Chen (2012), doi:10.24432/C5CG6D |

## Questions (`questions.jsonl`, 32)

| Type | Count |
|---|---|
| single_doc | 6 |
| excel (two-sheet workbook, CSV with refunds, sums over 1,568 rows) | 9 |
| join | 6 |
| compare | 5 |
| absent (including the scanned notice and two "pending" values) | 6 |

Scored with scorer v3 (eval/FIX-4.md); v2 shown for comparison. The key's own answers score 32 of 32 with 0
invented numbers under v2 and v3 (checked before committing).

## Decision rule (from eval/FIX-3.md rule 6, written before this set)

The configuration kept is the one with the most correct answers on this set, with 0 invented numbers and "not
on file" on every absent question; a tie goes to the cheaper one. If no multi-agent configuration beats the
plain baseline, the recommendation is the plain baseline plus the table agent only, and METRICS.md says so.
