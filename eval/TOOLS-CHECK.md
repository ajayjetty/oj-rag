# Tool registry: every action the model can cause, in one list

Owner's plan item 3, 2026-12-07. Free work. Written and committed before any code change.

## What is built

1. **One registry** (`ojrag/tools.py`) of every action a model's output can cause, each with a name, a plain
   description, a typed input schema and a typed output schema:
   - `search`: find the best chunks for a sub-question (from the router's plan);
   - `search_file`: the best chunks of one file the router named;
   - `run_sql`: run one SELECT on the SELECT-only table store (from the table agent);
   - `load_files`: load two files whole for a comparison (from the router's plan).
2. **Nothing else can run.** The answer pipeline calls these four only through the registry. A tool name not in
   the registry is refused; an input that fails its schema is refused before the tool runs; an output that
   fails its schema is refused before it is used. Each call is a trace step ("tool: run_sql") with its input,
   output and schema checks.
3. The old direct calls in the pipeline (search, SQL, file loading) are removed in the same change: none
   remains (counted by a test).
4. `ojrag tools` lists the registry with its schemas.

Answers do not change: the same functions run, now through the registry.

## Pass rule (free)

1. All existing tests pass, plus new ones: the registry holds exactly those four tools; an unknown tool name is
   refused; an input missing a field or of the wrong type is refused and the tool does not run; an output that
   breaks its schema is refused; the answer pipeline's source contains no direct call to search, SQL or file
   loading (count 0); a dry run's evidence and ledger are identical before and after; each tool call is a trace
   step with "schema: passed".
