# Status (2026-12-05)

| Part | State | Tested |
|---|---|---|
| Corpus, 42-question key | Done, committed before any run | n/a |
| Reading files, table store | Built; fix 1 applied | 10 free tests pass; clean-clone install checked before fix 1 |
| Chunking A to D, baseline, hybrid search | Built | Free retrieval run after fix 1, METRICS.md |
| Router, table agent, comparer, answerer, checker | Built | Answer run 1 on claude-opus-5-5, 26 test questions |
| Answer quality | Run 1: multi-agent 23 of 26, baseline 24 of 26, 0 invented numbers each, $2.22 | Multi-agent did not beat the baseline |
| Fix 1 (table names, arithmetic rule) | Built; free pass checks pass | Paid rerun not run |

Next: the paid rerun of fix 1 on all 42 questions, about $3.60 on claude-opus-5-5 (from run 1's measured
cost per question), waiting for the owner's yes through the orchestrator.

Only the owner decides: paid runs; making the repository public.
