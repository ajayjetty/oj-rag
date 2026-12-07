# Tool registry

Every action a model's output can cause to run is in one list, `ojrag/tools.py`. Nothing else can run: the
answer pipeline calls these only through the registry.

```bash
ojrag tools
```

| Tool | What it does | Input | Output | Caused by |
|---|---|---|---|---|
| `search` | Best text chunks for a sub-question (hybrid keyword and vector search, reranked) | query (text), k (whole number) | chunks: id, file, place, kind | The router's plan |
| `search_file` | Best text chunks of one named file | file, query, k | chunks | The router's list of files |
| `run_sql` | One SELECT on the table store; SQLite refuses anything else | sql | columns, row count, tables read | The table agent |
| `load_files` | Two files whole, for a comparison | files (list) | blocks: file, place | The router's comparison |

## The checks

| Check | When | What happens on failure |
|---|---|---|
| The name is registered | Before anything runs | Refused: "'x' is not a registered tool" |
| The input matches its schema | Before the tool runs | Refused; the tool does not run; a failed trace step |
| The output matches its schema | Before the output is used | Refused; a failed trace step |

Each call is a step in the run trace ("tool: run_sql") with its input, output and "schema: passed (input and
output)".

The models themselves do not call tools directly: the router, table agent, answerer and review each return one
JSON object checked against its schema (docs/TRACE.md), and the pipeline turns that object into registry calls.

## Proof

Free tests (`tests/test_free.py`, class `Tools`): the registry holds exactly these four; an unknown name, a
missing field and a wrong type are refused; a tool whose output breaks its schema is refused; the answer
pipeline contains no direct call to search, SQL or file loading (count 0); each tool call is a trace step with
both schema checks passed. Dry runs before and after the change gave identical evidence and model calls.
