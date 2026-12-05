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
