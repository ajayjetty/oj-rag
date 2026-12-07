# Paid run, not run: do entities and the ontology change answers?

Written 2026-12-07 before any run. Needs the owner's yes through the orchestrator.

## What it measures

The standard edition on the 42 development questions with `--entities` and `--ontology`, against the
standard edition's measured result on the same questions (run `answers-4`, slim: 42 of 42).

**What it can and cannot show.** The standard edition already answers all 42 development questions correctly,
so this run can only show harm (a right answer lost), not a gain. A gain can only be shown on a set where the
standard edition misses, for example a fresh set whose questions use the business's own terms or other
spellings than the files.

## Before it can run

The ontology must be reviewed: `ontology-starter.json` here is the starter (96 items, all proposed), and only
confirmed items reach the router. Someone with authority over the business terms (the owner, standing in for
a company's expert) marks items confirmed or rejected. Entities need no review to be used (`entities.json`
has no merges).

## Pass rule

At least 42 of 42 correct under scorer v3, 0 invented numbers, "not on file" on all 10 absent questions. A
lower score is reported as harm, with the questions and the cause.

## Command and cost

```bash
"$HOME/Desktop/Claude Projects/OpenJetty-work/heavy-slots/run-heavy.sh" ojrag-layers nice -n 15 .venv312/bin/python eval/answers.py run --system standard --split all --entities eval/layers-check/entities.json --ontology eval/layers-check/ontology-starter.json --out runs/layers-1 --model claude-opus-5-5
```

```bash
.venv312/bin/python eval/answers.py score --out runs/layers-1 --scorer v3
```

Estimated cost: about $2.50. Basis: the standard edition's measured $2.07 on these 42 questions, plus the
router's extra input with every ontology item confirmed and the entities added (a dry run measured 1,408 more
estimated tokens per question; real token counts have run about 1.8 times the characters-divided-by-4
estimate, so about 2,500 tokens, $0.01 per question at $4 per million).
