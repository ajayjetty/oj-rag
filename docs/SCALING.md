# Scaling: what grows, what breaks

Measured on one MacBook (Python 3.9, one process, no model calls) with 1, 5, 10 and 20 copies of the test
corpus (`eval/scaling.py`, `eval/scaling_prompts.py`; results in `runs/scaling-2026-12-07/`). Figures are
checked against those files by `tests/test_docs.py`.

## Measured

| Copies | Files | Build without the store | Search per query | Peak memory | Update after one file changes (store) |
|---|---|---|---|---|---|
| 1 | 20 | 0.1 s | 0.2 ms | 79 MB | |
| 10 | 200 | 1.1 s | 1.9 ms | 236 MB | |
| 20 | 400 | 2.3 s | 3.7 ms | 400 MB | 1.1 s |

One table on its own: 64,460 rows read into a single table and summed in 2.8 ms.

**Prompt size** (estimated tokens per call, characters divided by 4):

| Copies | Router | Table agent |
|---|---|---|
| 1 | 1,431 | 2,302 |
| 20 | 22,736 | 42,313 |

Every measure grew in step with the corpus: twenty times the files took about 20 times the build time,
between 16 and 20 times the search time and prompt size, and about 5 times the memory.

## What breaks first

| At | What breaks | Why |
|---|---|---|
| 10x | **Cost per question** | The router sees one line per file and table, and the table agent sees every table's card. Both prompts grow with the corpus, and each extra 10,000 input tokens costs $0.04 at the measured price |
| 100x (about 2,000 files) | **Prompt length** | Growing in step, the table agent's prompt would pass 200,000 tokens per call. That is a projection from the measured line, not a measurement |
| 100x | **Memory per process** | Tables are held in memory as Python objects; memory grew by about 17 MB per copy of the corpus |
| 100x | **Update time** | The store re-reads only changed files, but still loads every stored file and recomputes collection-wide weights on each update; at 20x that took 1.1 s |
| Any size | **Many users at once** | There is no server: each question is one process. Concurrency is limited by the machine and by the Anthropic API's rate limits for the key. Not measured |

## How each can be handled (design options, not built)

| Problem | Option |
|---|---|
| Prompts growing with the corpus | Search the table cards and the catalogue too, and send only the best matches to the router and table agent, as is already done for text |
| Memory | Keep table rows only in SQLite (on disk), not also as Python objects |
| Update time | Load stored files lazily, and keep collection-wide weights in the store |
| Many users | Run OJ RAG behind a small HTTP service with a worker pool (not built) |
