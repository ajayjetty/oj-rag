# Metrics

Every figure here comes from a committed run. Run `2026-12-05-retrieval`:
`run-heavy.sh ojrag-retrieval nice -n 10 python3 eval/retrieval.py runs/2026-12-05-retrieval`, then
`python3 eval/report.py runs/2026-12-05-retrieval/results.json`. Raw output: `runs/2026-12-05-retrieval/`
(results.json, per_question.jsonl). Cost: $0, no model called. Machine: one MacBook, pure Python 3.9.

## What was measured, and what was not

| Metric | State |
|---|---|
| Retrieval recall@3, @5, @10; all evidence found; precision; words read; time | **Measured** (free, below) |
| Answer correctness, citation correctness, "not on file" accuracy, invented-fact count | **Not measured.** Needs the agents to call a model: a paid run, sent to the orchestrator with model and cost first |
| Cost per question | $0 for retrieval. Model cost not measured yet |
| Neural embeddings, model rerank | Not measured (paid). "vector" below is TF-IDF over words and letter groups, not a neural embedding |

How to read the numbers: the test split has 25 questions with evidence, so one question is 4 points of
recall. Differences under about 8 points are one or two questions and should not be over-read.

Match granularity: PDF page, Excel sheet, Word section; CSV, email and contract files at file level
(these files are short). File-level matching flatters large chunks: a 512-word chunk often is the whole
file. "Words read @5" shows what that costs.

## Results

Ingest: 20 files, 53 prose blocks, 8 tables, 87.0 ms.
Pages with no text layer, stored as unreadable: scans/5-scanned-price-list.pdf p1; supplier-portal/6-half-scanned-price-list.pdf p2.
Questions: tune 16 (15 with evidence), test 26 (25 with evidence).

### Tuning sweep (tune split, hybrid + rerank)

| Setting | Units | Words per unit | Recall@5 | All evidence @5 | Precision@5 | Words read @5 |
|---|---|---|---|---|---|---|
| A fixed size=128 overlap=0% (chosen) | 27 | 84.1 | 97% | 93% | 39% | 475.0 |
| A fixed size=128 overlap=15% | 27 | 86.3 | 97% | 93% | 39% | 473.3 |
| A fixed size=256 overlap=0% | 24 | 94.6 | 97% | 93% | 36% | 550.4 |
| A fixed size=256 overlap=15% | 24 | 94.6 | 97% | 93% | 36% | 550.4 |
| A fixed size=512 overlap=0% | 24 | 94.6 | 97% | 93% | 36% | 550.4 |
| A fixed size=512 overlap=15% | 24 | 94.6 | 97% | 93% | 36% | 550.4 |
| B structure max=100 heading_prefix=no | 64 | 35.5 | 91% | 87% | 33% | 294.4 |
| B structure max=100 heading_prefix=yes (chosen) | 64 | 35.5 | 93% | 87% | 36% | 298.9 |
| B structure max=200 heading_prefix=no | 61 | 37.2 | 91% | 87% | 33% | 324.2 |
| B structure max=200 heading_prefix=yes | 61 | 37.2 | 93% | 87% | 36% | 322.1 |
| B structure max=400 heading_prefix=no | 61 | 37.2 | 91% | 87% | 33% | 324.2 |
| B structure max=400 heading_prefix=yes | 61 | 37.2 | 93% | 87% | 36% | 322.1 |
| C parent-child child=line (chosen) | 142 | 60.5 | 91% | 87% | 33% | 312.1 |
| C parent-child child=25 | 88 | 53.0 | 91% | 87% | 33% | 315.3 |
| D contextual max=100 header=full (chosen) | 64 | 56.7 | 93% | 87% | 41% | 418.8 |
| D contextual max=100 header=title | 64 | 49.6 | 93% | 87% | 40% | 368.2 |
| D contextual max=200 header=full | 61 | 58.5 | 93% | 87% | 40% | 450.9 |
| D contextual max=200 header=title | 61 | 51.2 | 93% | 87% | 40% | 398.7 |
| D contextual max=400 header=full | 61 | 58.5 | 93% | 87% | 40% | 450.9 |
| D contextual max=400 header=title | 61 | 51.2 | 93% | 87% | 40% | 398.7 |

### Search mode on the tune split (chosen setting per strategy)

| Strategy, search | Recall@3 | Recall@5 | All evidence @5 |
|---|---|---|---|
| A, bm25 | 78% | 86% | 80% |
| A, vector | 78% | 92% | 80% |
| A, hybrid | 78% | 94% | 87% |
| A, hybrid+rerank | 93% | 97% | 93% |
| B, bm25 | 76% | 91% | 80% |
| B, vector | 78% | 91% | 80% |
| B, hybrid | 76% | 91% | 80% |
| B, hybrid+rerank | 88% | 93% | 87% |
| C, bm25 | 73% | 91% | 80% |
| C, vector | 75% | 81% | 73% |
| C, hybrid | 80% | 91% | 80% |
| C, hybrid+rerank | 89% | 91% | 87% |
| D, bm25 | 78% | 91% | 87% |
| D, vector | 85% | 91% | 87% |
| D, hybrid | 83% | 93% | 87% |
| D, hybrid+rerank | 88% | 93% | 87% |

### Held-out test split

| Strategy, search | Recall@3 | Recall@5 | Recall@10 | All evidence @5 | Precision@5 | Words read @5 | ms per query | Index build ms |
|---|---|---|---|---|---|---|---|---|
| A, bm25 | 75% | 81% | 94% | 72% | 24% | 437.6 | 0.04 | 5.8 |
| A, vector | 83% | 91% | 100% | 84% | 28% | 456.8 | 0.13 | 6.0 |
| A, hybrid | 79% | 87% | 94% | 80% | 26% | 447.3 | 0.17 | 5.8 |
| A, hybrid+rerank | 81% | 89% | 94% | 84% | 26% | 464.4 | 0.19 | 5.9 |
| B, bm25 | 65% | 77% | 89% | 64% | 28% | 240.3 | 0.06 | 7.1 |
| B, vector | 81% | 86% | 100% | 80% | 33% | 210.5 | 0.26 | 6.6 |
| B, hybrid | 69% | 77% | 92% | 68% | 30% | 238.8 | 0.32 | 6.7 |
| B, hybrid+rerank | 77% | 79% | 92% | 72% | 29% | 265.0 | 0.34 | 6.6 |
| C, bm25 | 59% | 69% | 91% | 60% | 26% | 249.8 | 0.11 | 6.9 |
| C, vector | 73% | 90% | 94% | 88% | 36% | 287.0 | 0.51 | 7.1 |
| C, hybrid | 65% | 75% | 92% | 68% | 30% | 281.6 | 0.63 | 6.9 |
| C, hybrid+rerank | 71% | 77% | 92% | 72% | 30% | 295.0 | 0.64 | 6.8 |
| D, bm25 | 77% | 79% | 91% | 72% | 34% | 372.7 | 0.07 | 10.4 |
| D, vector | 93% | 99% | 100% | 96% | 46% | 356.6 | 0.25 | 10.3 |
| D, hybrid | 77% | 89% | 96% | 84% | 39% | 360.4 | 0.33 | 10.3 |
| D, hybrid+rerank | 79% | 89% | 96% | 84% | 38% | 387.7 | 0.37 | 10.3 |
| Baseline, vector | 87% | 93% | 100% | 84% | 26% | 604.3 | 0.64 | 135.2 |

### Test split by question type (recall@5, hybrid + rerank; baseline is vector only)

| Strategy | absent (n=5) | compare (n=5) | excel (n=6) | join (n=4) | single_doc (n=5) |
|---|---|---|---|---|---|
| A | 100% | 80% | 75% | 92% | 100% |
| B | 80% | 60% | 75% | 83% | 100% |
| C | 60% | 80% | 67% | 79% | 100% |
| D | 100% | 80% | 75% | 92% | 100% |
| Baseline | 100% | 90% | 92% | 79% | 100% |

## What the numbers say

1. **Contextual headers (strategy D) are the best chunking here.** With vector search, D finds 99% of
   evidence in the top 5 and all of a question's evidence on 96% of questions, while reading 357 words.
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

## Answer-level run: built, not run

The agents and the scorer are built (`eval/answers.py`); no answer has been produced by a model yet, so
there are no answer, citation, not-on-file or invented-fact figures. The run waits for the owner's yes on
its cost and on installing Python 3.10+ and the Anthropic SDK.

Estimated cost for the 26 test questions, from `python3 eval/answers.py estimate --split test --model <m>`.
Input tokens are estimated from a dry run of the real prompts (characters / 4). Output tokens are an
assumption (router 1,500, table agent 1,500, comparer 4,000, answerer 4,000, checker 2,000 per call,
thinking included), not a measurement, and they are most of the cost.

| Model | Multi-agent (109 calls) | Baseline (26 calls) | Both |
|---|---|---|---|
| claude-opus-5-5 | $5.63 | $2.22 | $7.85 |
| claude-sonnet-5-5 | $2.82 | $1.11 | $3.93 |
| claude-haiku-5-5 | $0.14 | $0.06 | $0.20 |

Estimated input: 138,277 tokens (multi-agent), 34,590 (baseline). Prices: Anthropic first-party list,
USD per million tokens, as cached 2026-11-03. The real run records exact tokens and cost per call.
