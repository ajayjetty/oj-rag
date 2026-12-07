# Deploying OJ RAG

## What runs where

| Part | Runs on | Leaves the machine? |
|---|---|---|
| Reading files, tables, search, SQL, the store, the trace, the audit log, governance | Your server | No |
| Database and SharePoint connectors | Your server, reading your systems | Only requests to your own database and to Microsoft Graph |
| The router, table agent, answerer and review | The Anthropic API, under your key | Yes: the question, the file list, the table descriptions and the retrieved text |

## On your own server or cloud

1. A Linux or macOS machine or container with Python 3.10 or newer (checked on macOS; Linux not checked).
2. Install from the repository: docs/INSTALL.md (online and offline steps).
3. Put the files where OJ RAG can read them, or list databases and SharePoint sites in a sources file
   (docs/CONNECTORS.md).
4. Build the stored index once: `ojrag index --corpus <folder> --index-dir <index folder>`.
5. Keep `.ojrag/` (traces, audit log, index) on storage only the right people can read.

## With your own key

Set `ANTHROPIC_API_KEY` in the service's environment (never in a file in the repository). Choose the model with
`--model` or `OJRAG_MODEL`; every measured result used `claude-opus-5-5` (docs/COST.md).

## Enterprise edition settings

| Setting | Flag | Document |
|---|---|---|
| Review flags | `--edition enterprise` | docs/EDITIONS.md |
| Audit log | `--audit-log <file>` | docs/TRACE.md |
| Data domains and access rules | `--domains <file> --user <name>` | docs/GOVERNANCE.md |
| Sources | `--sources <file>` | docs/CONNECTORS.md |
| Entities and ontology | `--entities <file>`, `--ontology <file>` | docs/ENTITIES.md, docs/ONTOLOGY.md |
| Stored index | `--index-dir <folder>` | docs/FRESHNESS.md |

OJ RAG does not log people in: the application in front of it must authenticate users and pass `--user`.

## Fully inside your network (sovereign mode)

**Not built.** Answering today needs the Anthropic API. Running with a local or open model inside your network,
with the same tests passing, is not built and has not been measured.

## Check a deployment

```bash
python3 -m unittest discover -s tests
```

```bash
ojrag files --corpus <folder>
```

```bash
ojrag ask --corpus <folder> --dry-run "<question>"
```

The tests and both commands send nothing anywhere.
