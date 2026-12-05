# Status (2026-12-05)

| Part | State | Tested |
|---|---|---|
| Architecture | Written; approved to build by the orchestrator | n/a |
| Corpus | 20 files, 9 source folders, no download | Ingest reads all 20; 2 scanned pages flagged unreadable |
| Question set | 42 questions, committed before any run | n/a |
| Ingestion and table store | Built | Free retrieval run |
| Chunking A to D, baseline | Built | Free retrieval run, METRICS.md |
| Hybrid search and free rerank | Built | Free retrieval run, METRICS.md |
| Router, table agent, comparer, answerer, checker | Not built | No |
| Answer correctness, citations, not-on-file, invented facts, model cost | Not measured | Needs a paid run |

Measured (test split, 25 questions with evidence, $0): contextual chunks (D) with vector search found 99% of
evidence in the top 5 reading 357 words; the plain baseline found 93% reading 604 words. Details and limits in METRICS.md.

Next: code the agents on the Anthropic API, a dry run with no key that prints prompts and token counts, then
send the orchestrator the paid answer-level command with model and estimated cost.

Only the owner decides: the paid answer-level run; making the repository public.
