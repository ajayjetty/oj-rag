# Fix 3 (proposed, not built): stop the checker deleting right answers; slim the pipeline

Written 2026-12-05 after the fresh run failed. Diagnosis: METRICS.md, "Fresh run diagnosis".

## The change

1. **The code figure check no longer withdraws anything.** It cannot tell "14,590.00 USD" from 14,590.00,
   "1 March 2011" from 2011-03-01, a figure quoted from the question, or a total the question asked for. It
   becomes a note in the trace only. Making it smarter would mean more code reading words, which the owner's
   rules rule out.
2. **Only the model checker may withdraw a sentence**, and only when it judges the cited evidence does not
   support it. On the fresh run this alone gives 32 of 33 on the saved answers (diagnosis, not a result).
3. **A slimmer path is measured beside the full one.** The table agent is where the measured value is. A
   second configuration runs: plain hybrid retrieval, plus the table agent when the router marks a table
   question, plus the answerer; no comparer, no checker. If it matches the full pipeline, it replaces it
   (the owner's rule: a new path deletes the old one), at lower cost.

## How it gets tested, given that fresh-set-1 is spent

1. Free: unit tests (a sentence with "USD" attached, a date written differently and an asked total are kept);
   replay of the fresh-run answers through the new checker logic as a check of the code, not as a score.
2. Paid, development questions (all 42), multi-agent full and slim: regression check. Estimate from run 2's
   measured cost per question ($0.0681): about $2.86 for the full pipeline; the slim one is cheaper, about
   $2.00 if its cost per question sits between the baseline's and the full pipeline's. Baseline does not
   need a rerun (unchanged).
3. Freeze, then a second fresh set (`fresh-set-2`), new files in another setting, written after the freeze
   and committed before any run, about 30 questions: all three configurations. Estimate from the fresh run's
   measured cost per question ($0.0505 full, $0.0248 baseline): about $1.52 + $0.74, plus the slim one,
   about $1.10: about $3.40.
4. Total for the whole test plan: about $8.30. Nothing runs without the owner's yes.

## Pass rule (to be committed before the fix is built)

On `fresh-set-2`: the configuration kept is the one with the most correct answers; it must have 0 invented
numbers and say "not on file" on every absent question. If neither multi-agent configuration beats the plain
baseline on correctness, the recommendation is to ship the plain baseline plus the table agent only, and
METRICS.md says so.
