# Fix 4 (proposed, not built)

Written 2026-12-06 after the fix 3 development check failed its declared mark (full 40 of 42 against 41).
Diagnosis: METRICS.md, "Development check diagnosis".

## Changes

A. **Query results carry their table's context.** Each SQL result passed as evidence also carries the table's
   title rows and the notes found inside it (for example "Net = Sales + Returns"), so the answerer and the
   checker see the definitions the sheet prints.
B. **Checker rule.** A sentence is supported when every fact in it (figure, date, name, cell, source,
   sender) is stated in the evidence it cites. A comparison, ranking, total or difference worked out from
   stated facts is supported; so is restating the question's own terms. A sentence is unsupported when it
   states a fact, cell, source or attribution the evidence does not give. This keeps the catches seen so far
   (wrong cell, wrong sender, a claim about files the evidence does not cover) and stops the two seen
   removals of right answers.
C. **Slim loads both files for a comparison.** When the router names two files to compare, both files go into
   the evidence whole, as in the full pipeline, but with no comparer model call.

Not changed: the pass marks, retrieval, the table agent, the answerer rules, scorer v2, the questions.

## Two ways forward (owner's choice)

1. **Fix both and rerun the development check for both**: about $4.65 (fix 3 check's measured cost: full
   $2.72, slim $1.93). Pass mark for full stays 41 of 42; slim stays without a mark. Then freeze, fresh-set-2
   with full, slim and baseline (about $3.36).
2. **Retire full now and fix slim only (C, plus A)**: rerun slim on the development set, about $1.93; then
   freeze, fresh-set-2 with slim and baseline (about $1.84). Reason: on the development check slim matched
   full's score at 29% less cost, and the comparer's value can be kept by loading both files (C). Cost: the
   checker's citation catches are lost.

Recommendation: option 1. The checker is the only part that has caught wrong citations, and the standard
asks for a checker that withdraws with a reason; fresh-set-2 then decides between full and slim on unseen
questions, as FIX-3 rule 6 already says.

## Pass rule (to be committed before the fix is built, if approved)

Development check: full at least 41 of 42 (unchanged), 0 invented numbers, "not on file" on all 10 absent
questions; slim reported. A failure stops the freeze again.
