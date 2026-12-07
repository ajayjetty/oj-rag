# Metrics

## Headline: fresh proof 2 (2026-12-06)

On 32 fresh questions over 12 files the system had never read (tag `fresh-set-2`, written after the code
freeze at `freeze-fresh-2` and committed before the run), scored with scorer v3:

| Configuration | Correct | Invented numbers | "Not on file" when absent | Cost per question | Seconds per question |
|---|---|---|---|---|---|
| **Slim** (router, search, table agent, answerer) | **32 of 32** | 0 | 6 of 6 | $0.0381 | 9.6 |
| Full (slim plus comparer and checker) | 31 of 32 | **1** | **5 of 6** | $0.0524 | 12.6 |
| Plain single-agent baseline | 28 of 32 | 0 | 6 of 6 | $0.0214 | 5.7 |

**By the rule written before this set (eval/FIX-3.md rule 6), slim is the configuration kept.** Real cost of
the run $3.58, all calls on `claude-opus-5-5`.

Full's two faults, stated plainly:
- **Missed absent question (g28).** The answer "Not on file: the fuel price notice is a scan with no text
  layer" was right, and the model checker withdrew it, reasoning that the evidence "does not identify the
  file as the fuel supplier's price notice ... apart from what the file name suggests". With that sentence
  gone, the answer no longer said "not on file". This is the third time the checker has removed a right
  answer (q12 and q17 in the fix 3 development check were the others).
- **One invented number (g13).** The answer says the invoice numbers "run from 512312 to 512454". Both
  numbers are in the evidence (the query returned the full invoice list), but the scorer reads that
  comma-joined list as one long number, so it could not find 512454 on its own. The figure is true; the flag
  is a scorer limit. The official count stays 1: the scorer is not changed after the run.

The baseline's 4 misses (g12 to g15) are all sums and counts over a table (the July fuel card total, and three
counts over the 1,568 retail rows): it said "not on file" each time. Slim and full answered all 9 table
questions.

Limits of this proof: 32 questions; 11 of the 12 files are made up for the test (one is real UCI retail data);
scanned pages are not read (no OCR), they are reported as unreadable.

Earlier: fresh proof 1 failed (multi-agent 24 of 33 against the baseline's 30), because a checker change
deleted right answers; it is kept in full below. `fresh-set-1` and now `fresh-set-2` are spent: nothing will
be tuned or scored on them again.


Every figure here comes from a committed run. Retrieval run `2026-12-05-retrieval-fix1`:
`run-heavy.sh ojrag-retrieval nice -n 15 python3 eval/retrieval.py runs/2026-12-05-retrieval-fix1`, then
`python3 eval/report.py runs/2026-12-05-retrieval-fix1/results.json`. Raw output: `runs/2026-12-05-retrieval-fix1/`
(results.json, per_question.jsonl). Cost: $0, no model called. Machine: one MacBook, pure Python 3.9.

## What was measured, and what was not

| Metric | State |
|---|---|
| Retrieval recall@3, @5, @10; all evidence found; precision; words read; time | **Measured** (free, below) |
| Answer correctness, citation correctness, "not on file" accuracy, invented-fact count | **Measured** in answer runs 1 and 2 (development questions) and the fresh run (below) |
| Cost and time per question | **Measured** in each answer run; retrieval alone is $0 |
| Neural embeddings, model rerank | Not measured (paid). "vector" below is TF-IDF over words and letter groups, not a neural embedding |

How to read the numbers: the test split has 25 questions with evidence, so one question is 4 points of
recall. Differences under about 8 points are one or two questions and should not be over-read.

Match granularity: PDF page, Excel sheet, Word section; CSV, email and contract files at file level
(these files are short). File-level matching flatters large chunks: a 512-word chunk often is the whole
file. "Words read @5" shows what that costs.

## Results

Current code (after fix 1), run `2026-12-05-retrieval-fix1`. Fix 1 changed the table cards (exact SQL
column names), which changes what search reads; the changes from the first run are listed under
"Fix 1 results" below. The first run stays in `runs/2026-12-05-retrieval/`.

Ingest: 20 files, 53 prose blocks, 8 tables, 75.2 ms.
Pages with no text layer, stored as unreadable: scans/5-scanned-price-list.pdf p1; supplier-portal/6-half-scanned-price-list.pdf p2.
Questions: tune 16 (15 with evidence), test 26 (25 with evidence).

### Tuning sweep (tune split, hybrid + rerank)

| Setting | Units | Words per unit | Recall@5 | All evidence @5 | Precision@5 | Words read @5 |
|---|---|---|---|---|---|---|
| A fixed size=128 overlap=0% (chosen) | 27 | 87.6 | 97% | 93% | 39% | 508.1 |
| A fixed size=128 overlap=15% | 27 | 89.9 | 97% | 93% | 39% | 505.4 |
| A fixed size=256 overlap=0% | 24 | 98.6 | 97% | 93% | 36% | 565.5 |
| A fixed size=256 overlap=15% | 24 | 98.6 | 97% | 93% | 36% | 565.5 |
| A fixed size=512 overlap=0% | 24 | 98.6 | 97% | 93% | 36% | 565.5 |
| A fixed size=512 overlap=15% | 24 | 98.6 | 97% | 93% | 36% | 565.5 |
| B structure max=100 heading_prefix=no | 64 | 37.0 | 91% | 87% | 33% | 307.2 |
| B structure max=100 heading_prefix=yes (chosen) | 64 | 37.0 | 93% | 87% | 36% | 311.7 |
| B structure max=200 heading_prefix=no | 61 | 38.8 | 91% | 87% | 33% | 337.0 |
| B structure max=200 heading_prefix=yes | 61 | 38.8 | 93% | 87% | 36% | 334.9 |
| B structure max=400 heading_prefix=no | 61 | 38.8 | 91% | 87% | 33% | 337.0 |
| B structure max=400 heading_prefix=yes | 61 | 38.8 | 93% | 87% | 36% | 334.9 |
| C parent-child child=line (chosen) | 142 | 61.2 | 91% | 87% | 33% | 321.1 |
| C parent-child child=25 | 88 | 54.1 | 91% | 87% | 33% | 329.7 |
| D contextual max=100 header=full (chosen) | 64 | 58.2 | 93% | 87% | 41% | 429.2 |
| D contextual max=100 header=title | 64 | 51.1 | 93% | 87% | 40% | 381.1 |
| D contextual max=200 header=full | 61 | 60.1 | 93% | 87% | 40% | 463.3 |
| D contextual max=200 header=title | 61 | 52.8 | 93% | 87% | 40% | 402.9 |
| D contextual max=400 header=full | 61 | 60.1 | 93% | 87% | 40% | 463.3 |
| D contextual max=400 header=title | 61 | 52.8 | 93% | 87% | 40% | 402.9 |

### Search mode on the tune split (chosen setting per strategy)

| Strategy, search | Recall@3 | Recall@5 | All evidence @5 |
|---|---|---|---|
| A, bm25 | 78% | 86% | 80% |
| A, vector | 78% | 92% | 80% |
| A, hybrid | 78% | 94% | 87% |
| A, hybrid+rerank | 93% | 97% | 93% |
| B, bm25 | 76% | 91% | 80% |
| B, vector | 78% | 91% | 87% |
| B, hybrid | 76% | 91% | 80% |
| B, hybrid+rerank | 88% | 93% | 87% |
| C, bm25 | 82% | 91% | 80% |
| C, vector | 75% | 81% | 73% |
| C, hybrid | 82% | 91% | 80% |
| C, hybrid+rerank | 89% | 91% | 87% |
| D, bm25 | 78% | 91% | 87% |
| D, vector | 85% | 91% | 87% |
| D, hybrid | 83% | 93% | 87% |
| D, hybrid+rerank | 88% | 93% | 87% |

### Held-out test split

| Strategy, search | Recall@3 | Recall@5 | Recall@10 | All evidence @5 | Precision@5 | Words read @5 | ms per query | Index build ms |
|---|---|---|---|---|---|---|---|---|
| A, bm25 | 75% | 81% | 94% | 72% | 24% | 441.3 | 0.04 | 6.1 |
| A, vector | 83% | 91% | 100% | 84% | 28% | 464.2 | 0.13 | 6.2 |
| A, hybrid | 77% | 87% | 94% | 80% | 26% | 456.8 | 0.17 | 6.1 |
| A, hybrid+rerank | 79% | 89% | 94% | 84% | 26% | 474.9 | 0.18 | 6.3 |
| B, bm25 | 65% | 77% | 89% | 64% | 28% | 245.9 | 0.06 | 6.9 |
| B, vector | 81% | 88% | 100% | 84% | 34% | 218.8 | 0.25 | 6.9 |
| B, hybrid | 67% | 77% | 92% | 68% | 30% | 242.6 | 0.32 | 7.0 |
| B, hybrid+rerank | 75% | 79% | 90% | 72% | 29% | 269.9 | 0.34 | 6.9 |
| C, bm25 | 61% | 69% | 91% | 60% | 26% | 257.0 | 0.11 | 7.0 |
| C, vector | 73% | 94% | 94% | 92% | 37% | 296.5 | 0.59 | 7.1 |
| C, hybrid | 65% | 79% | 92% | 72% | 30% | 296.1 | 0.63 | 7.2 |
| C, hybrid+rerank | 71% | 81% | 92% | 76% | 31% | 310.4 | 0.63 | 7.0 |
| D, bm25 | 77% | 79% | 91% | 72% | 34% | 379.6 | 0.07 | 10.4 |
| D, vector | 93% | 99% | 100% | 96% | 46% | 357.5 | 0.26 | 10.6 |
| D, hybrid | 79% | 89% | 95% | 84% | 39% | 362.2 | 0.32 | 10.2 |
| D, hybrid+rerank | 79% | 89% | 95% | 84% | 38% | 391.4 | 0.35 | 10.4 |
| Baseline, vector | 87% | 93% | 100% | 84% | 26% | 604.3 | 0.67 | 133.5 |

### Test split by question type (recall@5, hybrid + rerank; baseline is vector only)

| Strategy | absent (n=5) | compare (n=5) | excel (n=6) | join (n=4) | single_doc (n=5) |
|---|---|---|---|---|---|
| A | 100% | 80% | 75% | 92% | 100% |
| B | 80% | 60% | 75% | 83% | 100% |
| C | 80% | 80% | 67% | 79% | 100% |
| D | 100% | 80% | 75% | 92% | 100% |
| Baseline | 100% | 90% | 92% | 79% | 100% |

## What the numbers say

1. **Contextual headers (strategy D) are the best chunking here.** With vector search, D finds 99% of
   evidence in the top 5 and all of a question's evidence on 96% of questions, while reading 358 words.
   The plain baseline finds 93% and 84% while reading 604 words, about 1.7 times more text for the model.
   D's header (document title, version line, place) is what separates the October and November price lists.
2. **The search mode picked on the tune split did not win on the test split.** Hybrid with rerank was best
   or tied for best on the tune split for every strategy (table above; for example D: 93% recall@5 against 91% for vector alone, and 88% against 85% at recall@3), so it
   was the planned setting. On the test split vector alone is higher for every strategy (D: 99% against 89%).
   The tune split has 15 questions with evidence; the gap there is one question. Both are reported; the
   default stays as chosen until a larger question set decides it.
3. **Keyword search alone is the weakest mode** for every strategy (69% to 81% recall@5): questions use
   words like "pack weight" or "cap" that differ from the files' wording.
4. **Fixed-size settings 256 and 512 tie** because most files in this corpus are shorter than 256 words.
   The corpus is too small to separate them; that is a limit of the corpus, not a finding about chunk size.
5. **The baseline looks better on spreadsheet questions (92% against 75%), and this is misleading for
   answers.** The baseline finds the first 512 words of the flattened retail CSV, which counts as a hit at
   file level, but those words cannot answer "total value of invoice 489434" or a sum over 3,223 rows. The
   multi-agent design sends those questions to SQL over the table. Only the answer-level run will show the
   difference; until then this row is a retrieval figure only.
6. **What single-query retrieval misses**: questions that need three contracts at once (q20, q21, q30),
   where the top 5 holds two of three. In the design the router splits these into one sub-question per
   contract; that needs a model and is not measured yet.

## Answer-level run 1 (2026-12-05)

Run `runs/answers-1/`, run by the orchestrator with the commands in STATUS.md history: the 26 test questions,
multi-agent and baseline, every call on `claude-opus-5-5`. Scored by code (`eval/answers.py score`); tables
from `python3 eval/report_answers.py runs/answers-1/scores.json`. No refusals, no answer cut off.

**The multi-agent system did not beat the baseline.** It got 23 of 26 right against 24 of 26 (22 of 26 once
the scorer error found later is corrected; see "Fix 2 results"), cost 2.7 times
as much per question and took twice as long. Both made 0 invented numbers and said "not on file" on all 6
questions whose answer is absent.

| Metric | Multi-agent | Baseline |
|---|---|---|
| Correct, all questions | 23 of 26 | 24 of 26 |
| Correct, answer on file | 17 of 20 | 18 of 20 |
| Said not on file, answer absent | 6 of 6 | 6 of 6 |
| Said not on file, answer present (any mention) | 11 of 20 | 7 of 20 |
| of which: not on file instead of the answer (wrong) | 3 of 20 | 2 of 20 |
| of which: right answer plus a not-on-file note on a side point | 8 of 20 | 5 of 20 |
| Invented numbers | 0 | 0 |
| Citation precision | 72% | 66% |
| Citation recall | 98% | 93% |
| Cost, all questions | $1.62 | $0.60 |
| Cost per question | $0.0625 | $0.0231 |
| Seconds per question | 13.67 | 6.98 |

| Question type | Multi-agent | Baseline |
|---|---|---|
| absent | 6 of 6 | 6 of 6 |
| compare | 5 of 5 | 5 of 5 |
| excel | 3 of 6 | 4 of 6 |
| join | 4 of 4 | 4 of 4 |
| single_doc | 5 of 5 | 5 of 5 |

Wrong answers: Multi-agent: q10, q11, q16; Baseline: q14, q16.

Tokens: multi-agent 96 calls, 255,373 input and 30,174 output; baseline 26 calls, 68,015 input and 16,388
output. The cost estimate before the run was $7.85; the real cost was $2.22. Input was 1.8 times the
characters / 4 estimate and output was about one eighth of the assumed output, which is why the estimate
was high.

How to read "said not on file, answer present": the scorer counts any mention of "not on file". It splits
into wrong answers that said "not on file" instead of the answer, and right answers that add a "not on file"
note about a side point the question did not ask (for example q13: the right count of 166 invoices, plus
"the number of distinct return invoices is not on file").

## Why it lost: diagnosis from the per-question records

| Question | System | What happened | Cause |
|---|---|---|---|
| q10 pack weight | Multi | SQL returned the text "Wt (lbs)__text" instead of 2.6 | Table card shows column names as printed ("Wt (lbs)"), but the SQL columns are renamed ("wt_lbs"). SQLite reads an unknown double-quoted name as a text literal, so the query ran without error and returned the name itself |
| q11 ball valve price | Multi | 0 rows | Same cause: `WHERE "Item / Name" LIKE ...` compared a literal string, matched nothing |
| q16 total owed | Multi | SUM returned 0.0 | Same cause: `SUM("Owed (USD)")` summed a text literal |
| q16 total owed | Baseline | Listed $1,250.00 and $480.00, then said the total is not on file | The answerer rule "never estimate, divide, convert or fill in a value" was read as a ban on adding stated figures |
| q14 invoice total | Baseline | Listed all 8 lines, said "I have not calculated one" | Same rule |

All three multi-agent misses are one fault: the table agent was shown names that do not exist in the
database. The model's reasoning was right each time; the store gave it wrong data silently. The two baseline
misses are one prompt rule.

## Declared fix 1 (committed before the change)

Full text and pass rule: [eval/FIX-1.md](eval/FIX-1.md).

## Fix 1 free checks (before run 2)

Pass check 1, replay of every saved query from answer run 1 against the fixed store
(`python3 eval/fix1_check.py runs/answers-1/multi.jsonl`, output in `runs/answers-1/fix1-replay.txt`):
q10 returns 2.6 at Stock!E14; q11 returns 8.9, terms "net", at Quote!E5; q16 returns 1730.0 from 2 rows.
No query returns a column name as a value. **Passed.**

Pass check 2: a query naming a column that does not exist is refused with an error. **Passed.**

Pass check 3: 10 free tests pass. Retrieval was repeated. The chosen setting for every strategy is
unchanged. For the setting the system uses (D, hybrid + rerank) on the test split: recall@3 79% and recall@5
89%, both unchanged; recall@10 96% to 95%; words read @5 387.7 to 391.4. Other changes on the test split at
recall@5: B vector 86% to 88%, C vector 90% to 94%, C hybrid 75% to 79%, C hybrid + rerank 77% to 81%. The
baseline is unchanged (it has no table cards). **Passed (changes reported).**

The estimate for run 2 was about $3.60; the real cost was $3.86.

## Answer run 2, after fix 1 (2026-12-05)

Run `runs/answers-2/`, run by the orchestrator: all 42 questions, multi-agent and baseline, every call on
`claude-opus-5-5`. Same scorer as run 1. No refusals, no answer cut off. Cost $3.86 (multi-agent $2.86,
baseline $1.00). Tokens: multi-agent 158 calls, 454,835 input, 52,043 output; baseline 42 calls, 118,525
input, 26,291 output.

**The test split is no longer a clean held-out set.** Fix 1 was designed from the misses on those 26
questions, so 26 of 26 there shows the fix worked on the failures it was built for, not how the system does
on new questions. The 16 tune questions were not used to design fix 1 and are the fairer figure here. A fresh
question set, written after the code is frozen, is the final proof (below).

| Split | Multi-agent | Baseline |
|---|---|---|
| Test, 26 questions (used to design fix 1) | 26 of 26, 1 flagged number | 26 of 26, 7 flagged numbers |
| Tune, 16 questions (not used for fix 1) | 14 of 16, 2 flagged numbers | 11 of 16, 4 flagged numbers |

| Metric | Multi-agent | Baseline |
|---|---|---|
| Correct, all questions | 40 of 42 | 37 of 42 |
| Correct, answer on file | 30 of 32 | 27 of 32 |
| Said not on file, answer absent | 10 of 10 | 10 of 10 |
| Said not on file, answer present (any mention) | 14 of 32 | 10 of 32 |
| of which: not on file instead of the answer (wrong) | 0 of 32 | 3 of 32 |
| of which: right answer plus a not-on-file note on a side point | 14 of 32 | 7 of 32 |
| Invented numbers | 3 | 11 |
| Citation precision | 72% | 66% |
| Citation recall | 99% | 91% |
| Cost, all questions | $2.86 | $1.00 |
| Cost per question | $0.0681 | $0.0238 |
| Seconds per question | 14.51 | 6.72 |

| Question type | Multi-agent | Baseline |
|---|---|---|
| absent | 10 of 10 | 10 of 10 |
| compare | 8 of 8 | 7 of 8 |
| excel | 9 of 9 | 8 of 9 |
| join | 6 of 7 | 5 of 7 |
| single_doc | 7 of 8 | 7 of 8 |

Wrong answers: Multi-agent: q04, q22; Baseline: q04, q15, q17, q22, q30.

"Invented numbers" above is the run's official count: numbers in an answer that appear nowhere in the
evidence, the question or the key. Reading each one by hand (next section) found none that is a made-up
fact.

## Run 2 diagnosis from the per-question records

| Question | System | Scored | What the answer says | Cause |
|---|---|---|---|---|
| q04 phone price | Both | Wrong | "nine cents each, net, in packs of 200" | Right answer. The scorer does not read numbers written as words (a limit stated in eval/answers.py) |
| q22 gate valve price | Both | Wrong | "twenty-four dollars each, net, in packs of 2" | Same: right answer, written in words |
| q24 bolt price change | Multi | 2 flagged | "$0.18 to $0.19 ... an increase of $0.01" | $0.01 is a correct difference, not stated in the files. The code checker caught it and appended a withdrawal note, but the sentence stayed in the answer, and the note repeated the figure, so it counted twice |
| q26 dropped items | Multi | 1 flagged | A numbered list, items 1 to 9 | "7" is a list number, not a fact |
| q14, q29, q24, q30 | Baseline | 9 flagged | Line totals (12 x 6.95 = 83.40), differences (0.003), a sum ($430,000) | Correct arithmetic on stated values, not stated in the files |
| q22, q32 | Baseline | 2 flagged | "27 October", "M8" style text | Day of the month, and a number inside other text |
| q15 top product | Baseline | Wrong | "Not on file": summary sheet has no product rows | Real miss: a sum over 3,223 rows cannot be read from 5 chunks |
| q17 lowest BW-1005 price | Baseline | Wrong | Two of three offers; Quorrin's $0.085 missing | Real miss: retrieval did not return the stock export |
| q30 three contracts | Baseline | Wrong | "a third contract is not on file" | Real miss: retrieval returned two of three contracts |

So on the tune split the multi-agent system's 2 misses are scorer misses (number words), and the baseline's 3
real misses are the failures the design targets: sums over a table, and facts spread over several files.

## Declared fix 2 (committed before the change)

Full text and pass rule: [eval/FIX-2.md](eval/FIX-2.md).

## Fix 2 results (free checks)

1. 11 free tests pass, including the new one: a sentence that fails the figure check is left out of the
   answer, which ends "1 statement withdrawn: the cited files do not state it." **Passed.**
2. Scorer v2 re-score of runs 1 and 2 (no model call; `python3 eval/answers.py score --out runs/<run>
   --scorer v2`, files `scores-v2.json`). q04 and q22 score correct for both systems in run 2; the q26 list
   number is no longer counted. **Passed.**
3. A dry run of 3 questions completes with the sentence format. **Passed.**

**A scoring error in the official figures, found while building v2.** Scorer v1 accepted a number within
0.005 of the key. Checked with exact matching, two v1 verdicts change:
- Run 1, multi-agent q29 was scored correct but was wrong: its query on the stock export returned no rows
  (the same column-name fault as q10, q11 and q16) and it gave only the CSV's 0.024; v1 matched 0.024 to the
  key's 0.021. Run 1 multi-agent is **22 of 26**, not 23.
- Run 2, multi-agent q17 was scored correct only through the tolerance (0.09 near the key's 0.085). Read
  exactly, with number words, the answer does state 0.07, 0.085 and nine cents, and is correct.
The official v1 files are left as they were; the corrected counts are the v2 re-scores below.

| Re-score with scorer v2 | Multi-agent | Baseline |
|---|---|---|
| Run 1, 26 test questions | 22 of 26; invented 0; derived 0 | 24 of 26; invented 0; derived 0 |
| Run 2, all 42 questions | 42 of 42; invented 0; derived 2 | 39 of 42; invented 0; derived 10 |

"Derived" numbers are correct arithmetic on stated values that the files do not state themselves (run 2:
the multi-agent's $0.01 price change in q24, which fix 2 now removes when the checker withdraws it; the
baseline's line totals in q14, a $430,000 sum in q30, differences in q24 and q29, and an "8" from the file
name "8-price-update.csv" in q32). Run 2 baseline misses under v2: q15, q17, q30.

Code frozen for the fresh question set at tag `freeze-fresh-1`.

## Fresh question set

33 questions on 11 new files (a different setting: IT vendors and spend), written after the freeze and
committed at tag `fresh-set-1` before any run: [eval/fresh/README.md](eval/fresh/README.md). This is the
final proof; its results will be published here as they come, whether or not the multi-agent system wins.

Estimated cost on `claude-opus-5-5`, from run 2's measured cost per question ($0.0681 multi-agent, $0.0238
baseline): about $3.03 for both systems ($2.25 + $0.79). A dry run of the real prompts shows the fresh
multi-agent prompts are about 28% smaller per question than on the first corpus (4,026 against 5,610
estimated input tokens) and the baseline's about 9% larger, so the cost should be at or under that figure.

## Fresh run results (2026-12-05)

Run `runs/fresh-1/` by the orchestrator, 33 questions, both systems, `claude-opus-5-5`, scored with
`python3 eval/answers.py score --out runs/fresh-1 --scorer v2 --questions eval/fresh/questions.jsonl`.
No refusals, no answer cut off. Tokens: multi-agent 122 calls, 245,740 input, 34,235 output; baseline 33
calls, 99,113 input, 21,019 output. Real cost $2.48 against the $3.03 estimate.

| Metric | Multi-agent | Baseline |
|---|---|---|
| Correct, all questions | 24 of 33 | 30 of 33 |
| Correct, answer on file | 18 of 26 | 23 of 26 |
| Said not on file, answer absent | 6 of 7 | 7 of 7 |
| Said not on file, answer present (any mention) | 3 of 26 | 12 of 26 |
| of which: not on file instead of the answer (wrong) | 1 of 26 | 3 of 26 |
| of which: right answer plus a not-on-file note on a side point | 2 of 26 | 9 of 26 |
| Invented numbers | 0 | 0 |
| Citation precision | 67% | 61% |
| Citation recall | 88% | 97% |
| Cost, all questions | $1.67 | $0.82 |
| Cost per question | $0.0505 | $0.0248 |
| Seconds per question | 12.46 | 6.61 |

| Question type | Multi-agent | Baseline |
|---|---|---|
| absent | 6 of 7 | 7 of 7 |
| compare | 4 of 5 | 5 of 5 |
| excel | 5 of 9 | 6 of 9 |
| join | 4 of 6 | 6 of 6 |
| single_doc | 5 of 6 | 6 of 6 |

Wrong answers: Multi-agent: f05, f10, f11, f13, f14, f17, f18, f25, f32; Baseline: f12, f13, f14.

Derived numbers (correct arithmetic on stated values, not stated in the files): multi-agent 4, baseline 16.

## Fresh run diagnosis

Read from `runs/fresh-1/multi.jsonl`. Every one of the 9 multi-agent misses has the right answer in the
answerer's sentences, removed by the checker before it was shown:

| Question | What the answerer wrote (withdrawn) | Why the code figure check failed it |
|---|---|---|
| f05 | £30,000 falls in the £10,001 to £50,000 band, approved by the Chief Information Officer | "£30,000" comes from the question, not the evidence |
| f10 | Unpaid invoices with an amount total 10,580.00 USD | A total the question asked for; not printed in the file |
| f11 | Paid to Nimbusline: 14,590.00 USD, and each of the three invoices | "USD" attached to every figure, so none matched as written or as a number |
| f13 | Total net value 25,471.71 | "1 March 2011" is not in the query result, which holds 2011-03-01 |
| f14 | Finland, 194 lines | Same: "1 March 2011" |
| f17 | Claim on 2 June is inside the 30-day limit | "30-day" does not match "30 days" |
| f18 | NH-0826 is 5,380.00, $180.00 above the fee | "August 2026" against "2026-08"; $180 is the asked difference |
| f25 | February 4,990.00 against January 4,800.00 | "February 2026" against "2026-02"; the difference 190.00 |
| f32 | Not on file: no rows for 2 March 2011 | The dates are from the question, not the evidence |

The model checker withdrew 4 sentences in all (f13, f17, f27 twice); none of them decided a verdict.

Counterfactual re-score, for diagnosis only (`python3 eval/fresh_diagnosis.py runs/fresh-1`, output in
`runs/fresh-1/diagnosis.json`). These are not results: they are computed on a spent set after seeing it.

| Same saved answers | Correct | Invented |
|---|---|---|
| As shown (official) | 24 of 33 | 0 |
| Nothing withdrawn (the behaviour before fix 2) | 32 of 33 | 0 |
| Only the model checker's withdrawals | 32 of 33 | 0 |

The one remaining miss, f17, says "Yes ... claimed by email on Tue, 02 Jun 2026", which is right; scorer v2
does not read the date written as "02 Jun 2026". The scorer is not changed after the fact.

The baseline's 3 misses (f12, f13, f14) are all counts and sums over the 1,361 retail rows, where it said
"not on file". The multi-agent table agent wrote correct SQL for all three.

## What this says about the design

- The part of the multi-agent design with measured value is the table agent: exact counts and sums over
  whole tables, with cells cited. The baseline cannot do these over large tables (fresh f12 to f14 over
  1,361 rows; development q15 over 3,223 rows); it can on small ones by adding the lines it retrieved.
- The code figure check, which fix 2 allowed to delete sentences, destroyed more right answers (9) than it
  removed wrong ones (0 on this run). The model checker has not changed a verdict in any run.
- The extra agents cost 2.0 times as much per question and take about twice as long.

Proposed fix 3 and its test plan: [eval/FIX-3-PROPOSAL.md](eval/FIX-3-PROPOSAL.md). Not built, not run.

## Fix 3 free checks (2026-12-06)

Declared first in [eval/FIX-3.md](eval/FIX-3.md), approved by the owner.
1. 13 free tests pass on Python 3.9.6 and 3.12.8, including: a code figure-check failure leaves the sentence
   in the answer; a model "not supported" verdict removes it; the slim configuration makes no comparer or
   checker call. **Passed.**
2. The saved fresh-run checker decisions replayed through the fix 3 logic (a check of the code, not a score;
   `runs/fresh-1/fix3-replay.txt`): sentences withdrawn go from 30 to 4, and 0 are withdrawn by the code
   check (26 before). **Passed.**

Next, before any fresh run: the paid check on the 42 development questions, full and slim.

## Fix 3 development check: FAILED its pass mark (2026-12-06)

Run `runs/answers-3/` by the orchestrator: the 42 development questions, full and slim, `claude-opus-5-5`,
scorer v2. No refusals, no answer cut off. Real cost $4.65 (full $2.72, slim $1.93). Tokens: full 156 calls,
446,697 input, 46,567 output; slim 109 calls, 332,951 input, 30,008 output.

**Full got 40 of 42. The pass mark declared in eval/FIX-3.md before the run was 41 of 42, so the check
failed.** The mark is not changed after the fact. Per FIX-3 rule 5: no freeze and no fresh run until the
cause is fixed and the development check is rerun. Slim also got 40 of 42 (it had no pass mark), at 29% less
cost per question and 35% less time.

| Metric | Multi-agent (full) | Multi-agent (slim) |
|---|---|---|
| Correct, all questions | 40 of 42 | 40 of 42 |
| Correct, answer on file | 30 of 32 | 30 of 32 |
| Said not on file, answer absent | 10 of 10 | 10 of 10 |
| Said not on file, answer present (any mention) | 2 of 32 | 5 of 32 |
| of which: not on file instead of the answer (wrong) | 1 of 32 | 1 of 32 |
| of which: right answer plus a not-on-file note on a side point | 1 of 32 | 4 of 32 |
| Invented numbers | 0 | 0 |
| Derived numbers (scorer v2) | 2 | 2 |
| Citation precision | 74% | 74% |
| Citation recall | 96% | 98% |
| Cost, all questions | $2.72 | $1.93 |
| Cost per question | $0.0647 | $0.0460 |
| Seconds per question | 13.81 | 9.04 |

| Question type | Multi-agent (full) | Multi-agent (slim) |
|---|---|---|
| absent | 10 of 10 | 10 of 10 |
| compare | 8 of 8 | 6 of 8 |
| excel | 8 of 9 | 9 of 9 |
| join | 6 of 7 | 7 of 7 |
| single_doc | 8 of 8 | 8 of 8 |

Wrong answers: Multi-agent (full): q12, q17; Multi-agent (slim): q26, q27.

## Development check diagnosis

The scorer is not at fault: in all four misses the key fact is missing from the answer shown.

| Question | Config | What happened | Cause |
|---|---|---|---|
| q12 France net sales | Full | The answer "1024.29 GBP (Value (GBP) / Net)" was withdrawn by the model checker: "it does not say that Net means sales plus returns" | The sheet does say so ("Net = Sales + Returns", a note row in the table), but that note is on the table card, not in the query result the checker saw. The checker lacked the context, and judged a restatement of the question's own words as an added fact |
| q17 lowest BW-1005 price | Full | "The lowest figure on file is $0.07 (list)" was withdrawn: "the comparison is a conclusion the evidence does not state" | The checker treats a comparison worked out from stated figures as unsupported. The question asks for exactly that comparison |
| q26 items dropped | Slim | "The files cannot confirm which items were dropped": it saw 6 of 11 October rows and 3 of 8 November rows | Slim has no comparer, and the comparer step is also what loads both files whole. Slim saw only the chunks search returned. It did not guess; it said the lists were incomplete |
| q27 policy changes | Slim | Compared only the approval table; listed other sections as "only one version on file" | Same: retrieval returned v1 sections for some headings and v2 for others |

What the model checker does, read sentence by sentence across the development check and the fresh run (15
withdrawals): some are real catches, for example a wrong cell cited (q41: the name is in Quote!B7, not A7),
a claim about two files when the evidence covers one (q23), a remark attributed to the wrong sender (f27).
Two removed the answer itself (q12, q17). The rest removed side remarks and changed no verdict. So the
checker has value for citation accuracy, but its rule on "conclusions" is too strict.

Proposed fix 4: [eval/FIX-4-PROPOSAL.md](eval/FIX-4-PROPOSAL.md). Not built.

## Code review note on scorer v2 (2026-12-06)

The whole-repository review ([docs/CODE-REVIEW-2026-12-06.md](docs/CODE-REVIEW-2026-12-06.md)) found that
scorer v2 calls a number "derived" when it equals any sum, difference, product or quotient of any two numbers
in the evidence, so a small invented number could be counted as derived. Every number v2 classed as derived in
the fresh run (multi-agent 4, baseline 16) and the fix 3 development check (2 and 2) was read by hand: all
are real arithmetic on stated values (line totals such as 2 x 7.95 = 15.90, differences such as $0.01 and
190.00, a decrease of 8000) or counts such as "5 statements withdrawn". None is a made-up fact, so "0
invented numbers" stands for these runs. The scorer will be tightened before any new set is scored.

## Fix 4 free checks (2026-12-06)

Declared first in [eval/FIX-4.md](eval/FIX-4.md) with the code-review fixes; option 1, decided by the
orchestrator. The paid development rerun has not run.
1. 22 free tests pass on Python 3.9.6 and 3.12.8. New ones: PRAGMA, ATTACH, CREATE, DELETE and INSERT are
   refused; a corrupt PDF, an HTML-only email and a cp1252 CSV no longer stop the corpus; a CSV with no number
   is kept as text; a byte-order mark no longer enters a column name; repeated Word table headers keep both
   values; a column from another table and a name hidden behind a comment are refused; query results carry
   their table's notes; slim loads both files whole for a comparison, with no comparer call; scorer v3 counts
   a number as derived only when the answer shows its working, skips the withdrawal line, and counts unknown
   citation ids as misses. **Passed.**
2. Retrieval rerun (`runs/2026-12-06-retrieval-fix4/`): every recall, precision and word count is identical
   to the published fix 1 run. **Passed, no change.**
3. Fix 1 replay: q10 2.6 at Stock!E14, q11 8.9 net, q16 1730.0; no column name returned as a value.
   **Passed.**
4. Extra check, not in the pass rule: all 97 saved queries from answer runs 2 and 3 and the fresh run still
   run under the stricter name check and the SELECT-only authorizer (0 refused).

Next: the paid development rerun, 42 questions, full and slim, about $4.65, after the owner's yes.

## Fix 4 development check: PASSED (2026-12-06)

Run `runs/answers-4/` by the orchestrator on the owner's yes: the 42 development questions, full and slim,
`claude-opus-5-5`, scored with scorer v3 (and v2 for comparison, `scores-v2.json`). No refusals, no answer
cut off. Real cost $4.82 (full $2.75, slim $2.07) against the $4.70 estimate. Tokens: full 158 calls, 472,815
input, 43,132 output; slim 111 calls, 353,917 input, 32,490 output.

**Pass mark from eval/FIX-4.md: full at least 41 of 42 under v3, 0 invented, "not on file" on all 10 absent
questions. Full: 42 of 42, 0 invented, 10 of 10. Passed.** Slim (no mark): 42 of 42, 0 invented, 10 of 10,
25% cheaper per question and 27% faster. The model checker withdrew 5 sentences in the full run and none of
them changed a verdict.

These 42 questions have been used to build every fix, so this is a regression check, not evidence of how the
system does on new questions. That evidence is the next step: fresh-set-2.

| Metric | Multi-agent (full) | Multi-agent (slim) |
|---|---|---|
| Correct, all questions | 42 of 42 | 42 of 42 |
| Correct, answer on file | 32 of 32 | 32 of 32 |
| Said not on file, answer absent | 10 of 10 | 10 of 10 |
| Said not on file, answer present (any mention) | 3 of 32 | 3 of 32 |
| of which: not on file instead of the answer (wrong) | 0 of 32 | 0 of 32 |
| of which: right answer plus a not-on-file note on a side point | 3 of 32 | 3 of 32 |
| Invented numbers | 0 | 0 |
| Derived numbers | 1 | 2 |
| Citation precision | 75% | 76% |
| Citation recall | 99% | 99% |
| Cost, all questions | $2.75 | $2.07 |
| Cost per question | $0.0656 | $0.0492 |
| Seconds per question | 13.45 | 9.88 |

| Question type | Multi-agent (full) | Multi-agent (slim) |
|---|---|---|
| absent | 10 of 10 | 10 of 10 |
| compare | 8 of 8 | 8 of 8 |
| excel | 9 of 9 | 9 of 9 |
| join | 7 of 7 | 7 of 7 |
| single_doc | 8 of 8 | 8 of 8 |

Wrong answers: Multi-agent (full): none; Multi-agent (slim): none.

## Fresh proof 2: full tables (2026-12-06)

Run `runs/fresh-2/` by the orchestrator. Scorer v3 (`scores-v3.json`); v2 for comparison (`scores-v2.json`:
slim 32, full 31, baseline 28 correct). No refusals, no answer cut off. Tokens: full 120 calls, 260,740 input,
31,639 output; slim 83 calls, 182,766 input, 24,434 output; baseline 32 calls, 87,088 input, 16,861 output.

| Metric | Multi-agent (full) | Multi-agent (slim) | Baseline |
|---|---|---|---|
| Correct, all questions | 31 of 32 | 32 of 32 | 28 of 32 |
| Correct, answer on file | 26 of 26 | 26 of 26 | 22 of 26 |
| Said not on file, answer absent | 5 of 6 | 6 of 6 | 6 of 6 |
| Said not on file, answer present (any mention) | 3 of 26 | 6 of 26 | 8 of 26 |
| of which: not on file instead of the answer (wrong) | 0 of 26 | 0 of 26 | 4 of 26 |
| of which: right answer plus a not-on-file note on a side point | 3 of 26 | 6 of 26 | 4 of 26 |
| Invented numbers | 1 | 0 | 0 |
| Derived numbers | 7 | 7 | 9 |
| Citation precision | 67% | 66% | 62% |
| Citation recall | 97% | 100% | 93% |
| Cost, all questions | $1.68 | $1.22 | $0.69 |
| Cost per question | $0.0524 | $0.0381 | $0.0214 |
| Seconds per question | 12.62 | 9.58 | 5.7 |

| Question type | Multi-agent (full) | Multi-agent (slim) | Baseline |
|---|---|---|---|
| absent | 5 of 6 | 6 of 6 | 6 of 6 |
| compare | 5 of 5 | 5 of 5 | 5 of 5 |
| excel | 9 of 9 | 9 of 9 | 5 of 9 |
| join | 6 of 6 | 6 of 6 | 6 of 6 |
| single_doc | 6 of 6 | 6 of 6 | 6 of 6 |

Wrong answers: Multi-agent (full): g28; Multi-agent (slim): none; Baseline: g12, g13, g14, g15.

## Editions (2026-12-06)

Owner's decision: two editions on the slim answer path. Standard (the default) is the path measured above
(fresh proof 2: 32 of 32). Enterprise is the same path plus a review that flags doubtful sentences with reasons
and never deletes. The full configuration is retired. The pass rule was declared first
([eval/EDITIONS-CHECK.md](eval/EDITIONS-CHECK.md)).

Free checks: 21 tests pass on Python 3.9.6 and 3.12.8 (standard makes no checker or comparer call; enterprise
makes a checker call and no comparer call; a flagged sentence keeps its text and gets a marker; an unknown
edition is refused). No comparer, config or withdrawal code path remains in `ojrag/` or the runnable parts of
`eval/` (the scorer keeps reading the labels and the withdrawal line of runs saved before, as records).
Re-scoring the saved fix 4 and fresh proof 2 runs gives the same figures as published. **Passed.**

Paid check (enterprise on the 42 development questions): run `runs/editions-1/`, below.

### Enterprise edition check: PASSED (2026-12-06)

Run by the orchestrator on the owner's yes: the 42 development questions, enterprise edition,
`claude-opus-5-5`, scorer v3. No refusals, no answer cut off. Real cost $2.61 ($0.0622 per question, 12.4 s);
152 calls, 448,822 input tokens, 40,840 output.

| Pass rule (eval/EDITIONS-CHECK.md) | Result |
|---|---|
| At least 41 of 42 correct | **42 of 42** |
| 0 invented numbers | **0** (2 derived: arithmetic shown in the answer) |
| "Not on file" on all 10 absent questions | **10 of 10** |
| Nothing deleted from any answer | **0 sentences missing**: every sentence the answerer wrote is in the answer shown (checked by code on all 42 records) |
| Flag count, each with a reason | 17 flags in 15 answers, all with reasons (below) |

So the enterprise edition matched the standard edition's 42 of 42 on these questions, at $0.0622 against
$0.0492 per question. These questions were used to build the fixes; the editions have not been measured on a
fresh set.

**What the 17 flags were.** 14 come from the code figure check and are false alarms: a date written another way
than in the data ("1 December 2009" against 2009-12-01: q13, q15, q38), a figure or code taken from the
question rather than the evidence ($280,000 in q08; BW-1005, BW-3002, BW-5003, MSA-004, PV-703, QH-0101), a
unit attached ("8.9 USD", "net 60 days"), a correct difference ($0.01 in q24), and "6" counted twice in q27.
The other 3 come from the model review, and all three are real citation points: a sentence cited e4 for "net of
trade discount", which only e2 states (q29); a party name taken from an evidence header, not the cited line
(q30); and "only MSA-002 renews" stated without citing the other two contracts (q30). None of the 17 marks a
wrong figure. Next change proposed: code figure-check notes go to the trace only, and the answer's "[flag N]"
markers come from the model review alone, so a reader sees the 3 real points without the 14 false alarms.

## Run trace and audit log: free checks (2026-12-06)

Declared first in [eval/TRACE-AUDIT-CHECK.md](eval/TRACE-AUDIT-CHECK.md). No paid run: answers do not change.
1. 25 free tests pass on Python 3.9.6 and 3.12.8, including: the schema validator rejects a missing field, a
   wrong type, an extra field and a value outside its list; an invalid router plan stops the answer with a
   failed step in the trace; a full run records router, search, table, run query, answerer, figure check and
   review, each model step "passed" with its tokens; `ojrag trace` prints a saved trace; the audit log verifies
   after two answers and fails after one line is edited or removed; enterprise flags come only from the model
   review. **Passed.**
2. The 42 saved enterprise answers (runs/editions-1) re-rendered with the new flag rule: the answer text is
   identical apart from markers in 42 of 42, and the flags drop from 17 to 3 (`runs/editions-1/flag-rule-replay.txt`).
   **Passed.**
3. Re-scoring the saved fix 4, fresh proof 2 and editions runs gives the published figures. **Passed.**

## Governance: free checks (2026-12-06)

Declared first in [eval/GOVERNANCE-CHECK.md](eval/GOVERNANCE-CHECK.md). 32 free tests pass, including (with
corpus/domains-example.json, three made-up units): a purchasing user never sees, searches or queries finance
files and the finance table does not exist for them; a user in two groups sees both; unassigned files are
hidden by default; a user with no groups gets "no files you may read" and no model call; the trace and audit
record user, domains and hidden count without hidden file names; the standard edition refuses `--domains`;
without a domains file the enterprise ledger and evidence are identical. **Passed.** No paid run: answers over
permitted files do not change.

## Connectors: free checks (2026-12-06)

Declared first in [eval/DB-CONNECTOR-CHECK.md](eval/DB-CONNECTOR-CHECK.md) and
[eval/SHAREPOINT-CONNECTOR-CHECK.md](eval/SHAREPOINT-CONNECTOR-CHECK.md). 39 free tests pass on Python 3.9.6 and
3.12.8, including:
- Database: a real SQLite file is read into typed tables (a sum over unpaid invoices returns 1730.0; addresses
  name the primary key; NULL is "not stated"); a write through the connector's connection is refused; for
  Postgres, MySQL and SQL Server a stand-in connection records exactly the read-only session command (Postgres,
  MySQL), two catalogue SELECTs and one SELECT per table; unknown dialect, missing variable and missing driver
  give clear errors; a governance domain on `db:erp/` hides the tables from outsiders. **Passed.**
- SharePoint, with stand-in Graph responses: only GET requests plus the one sign-in POST; the first sync
  follows the next link, downloads 2 files, skips the folder, saves the delta link, SHA-256 and permissions; the
  second sync skips the unchanged file and downloads the changed one; the third marks a deleted file removed,
  keeps its copy and drops it from the corpus; governance requires both the domain rule and the file's
  permissions. **Passed.**

Not tested: a live Postgres, MySQL or SQL Server, and a live Microsoft 365 tenant.

## Entity resolution: free checks (2026-12-07)

Declared first in [eval/ENTITIES-CHECK.md](eval/ENTITIES-CHECK.md); two examples in it were corrected to what
the corpus contains before any test ran (the correction is in the file). 42 free tests pass, including:
BW-1005 found as one entity in three files, BW-2003 in two; "Made-up Builders Ltd" with role Customer; dates
not entities; "quorrin" and "Quorrin Hardware" proposed, not merged; merge and unmerge each logged, the merge
kept and marked reversed; the router's prompt unchanged without an entities file. **Passed.** On the test corpus:
97 entities, 26 of them in two or more files.

## Ontology layer: free checks (2026-12-07)

Declared first in [eval/ONTOLOGY-CHECK.md](eval/ONTOLOGY-CHECK.md). 44 free tests pass, including: code-family
types BW, QH, PV, MSA and INV with examples; column types Customer and Approver; the relation Invoice with
Customer; the term "2. Payment terms"; every item proposed; regenerating keeps experts' edits, adds no duplicate
and marks a vanished item; only confirmed items reach the router. **Passed.** Starter on the test corpus: 96
items (49 terms, 22 types, 14 attributes, 11 relations).

## Tool registry: free checks (2026-12-07)

Declared first in [eval/TOOLS-CHECK.md](eval/TOOLS-CHECK.md). 48 free tests pass on Python 3.9.6 and 3.12.8,
including: exactly four registered tools; unknown name, missing field and wrong type refused; a bad output
refused; no direct search, SQL or file-loading call left in the answer pipeline (count 0); every tool call a
trace step with both schema checks passed. Dry runs of three questions in both editions gave identical evidence
and model calls before and after the change. **Passed.**

## Freshness and stored index: free checks (2026-12-07)

Declared first in [eval/FRESHNESS-INDEX-CHECK.md](eval/FRESHNESS-INDEX-CHECK.md). 51 free tests pass on Python
3.9.6 and 3.12.8, including, on a copy of the test corpus: first update 20 files parsed, every piece computed;
second update 0 parsed, 0 computed, 64 reused; one edited email: 1 file parsed, only its pieces computed; a
deleted file marked removed, its stored parse kept, left out of answers; a different model id recomputes every
piece; search results and a SQL sum identical with and without the store; each evidence item's version equal to
its file's SHA-256 prefix. Without `--index-dir`, dry runs of three questions in both editions are identical to
before. **Passed.**

## Scaling: free measurement (2026-12-07)

`eval/scaling.py` and `eval/scaling_prompts.py` on 1, 5, 10 and 20 copies of the test corpus, one process each,
no model calls (`runs/scaling-2026-12-07/`). Build, search time, prompt size and memory all grew in step with
the corpus: at 20 copies (400 files) the build took 2.3 s, search 3.7 ms per query, peak memory 400 MB, and the
router's and table agent's prompts about 22,736 and 42,313 estimated tokens. Details: docs/SCALING.md.

## Documents checked against results (2026-12-07)

docs/LAYERS.md, EVALUATION.md, COST.md, DEPLOY.md and SCALING.md written. `tests/test_docs.py` checks that every
figure they quote equals the value computed from the stored run files (`eval/doc_figures.py`), that every
file, `ojrag` command and flag any document names exists, and that the "not built" claims hold in the code.
56 free tests pass. **Passed.**
