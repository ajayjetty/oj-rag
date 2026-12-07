# Ontology: the business's own terms

An ontology here is a short, reviewed list of the things a business talks about (product codes, customers,
contracts, approvers), what they are called in different files, and how they relate (an invoice has a
customer). OJ RAG writes a starter from the files; the business's experts correct it.

## When it is needed, and when it is not

| Needed | Not needed |
|---|---|
| Many sources name the same thing differently ("Item No.", "sku", "Item / Code") | One source, or sources that already use the same names |
| Questions use the business's words, not the files' (a "line" for a product family the files call by code) | Plain questions that use the words in the files |
| Compliance or policy rules must be checked by meaning (which contracts count as "supplier agreements") | Lookups of a stated figure |
| New staff ask questions and do not know the files' vocabulary | A small team that wrote the files |

Every result in METRICS.md was measured without an ontology. Whether one improves answers on a given
company's files has to be measured on that company's questions.

## The starter (made by code, from structure)

| Kind | Where it comes from | Example from the test corpus |
|---|---|---|
| type: code family | The letters before the dash in codes | "BW code" (BW-1001, BW-1005), "MSA code" |
| type: column | Short text columns in tables | "Customer", "Approver", "Country" |
| attribute | Number columns, attached to the table's key column | "Item No. has Net $" |
| relation | The key column with each other text column | "Invoice with Customer" |
| term | Word and text section headings; table column names | "2. Payment terms", "Owed (USD)" |

Every item starts as **proposed**, with examples and the files it was found in.

## The reviewed file

```bash
ojrag ontology --corpus <folder> --file ontology.json
```

Creates the file, or updates it. Experts then edit, for any item:

| Field | Meaning |
|---|---|
| `status` | `proposed`, `confirmed` or `rejected` |
| `label` | The business's name for it ("Quorrin product code") |
| `definition` | One sentence in the business's words |
| `synonyms` | Other names for the same thing ("Item No.", "sku") |

Running `ojrag ontology` again never overwrites these fields and never deletes an item: new findings are added
as proposed, and an item whose source is gone is marked `not_found_in_corpus`. Keep the file under review like
any policy (a pull request, a named approver).

```bash
ojrag ask --corpus <folder> --ontology ontology.json "<question>"
```

Adds the confirmed items (with labels, synonyms and definitions) to what the router reads. Rejected,
proposed and not-found items are left out. Without `--ontology`, answers are unchanged.

## Proof

Free tests (`tests/test_free.py`, class `Ontology`): the starter has the code families BW, QH, PV, MSA and INV
with examples, the column types Customer and Approver, the relation Invoice with Customer, the term "2. Payment
terms", all proposed; regenerating keeps an expert's confirmed status, label and synonyms, adds nothing twice
and marks a vanished item instead of removing it; only confirmed items reach the router's prompt.
