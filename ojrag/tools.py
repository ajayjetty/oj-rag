"""Tool registry: every action a model's output can cause, in one list (docs/TOOLS.md).

The answer pipeline runs these only through `dispatch`, which refuses an unknown name, checks the input against
its schema before the tool runs, and checks the output against its schema before it is used.
"""
from dataclasses import dataclass

from .trace import validate


class ToolRefused(Exception):
    pass


@dataclass
class Tool:
    name: str
    description: str
    input_schema: dict
    output_schema: dict
    fn: object


def _obj(props, required=None):
    return {"type": "object", "additionalProperties": False, "required": required or list(props), "properties": props}


S = {"type": "string"}
I = {"type": "integer"}
CHUNK = _obj({"id": S, "file": S, "loc": S, "kind": S})


def _search(corpus, args):
    from .agents import SEARCH_MODE
    units = [u for u in corpus.index.search(args["query"], SEARCH_MODE, args["k"]) if u.kind == "prose"]
    return {"chunks": [{"id": u.uid, "file": u.file, "loc": u.addrs[0][1], "kind": u.kind} for u in units]}, units


def _search_file(corpus, args):
    from .agents import SEARCH_MODE
    from .search import Index
    sub = [u for u in corpus.units if u.file == args["file"] and u.kind == "prose"]
    units = Index(sub).search(args["query"], SEARCH_MODE, args["k"]) if sub else []
    return {"chunks": [{"id": u.uid, "file": u.file, "loc": u.addrs[0][1], "kind": u.kind} for u in units]}, units


def _run_sql(corpus, args):
    cols, rows = corpus.run_sql(args["sql"])
    used = corpus.tables_in(args["sql"])
    return {"columns": [str(c) for c in cols], "rows": len(rows),
            "tables": [n for n, _ in used]}, (cols, rows, used)


def _load_files(corpus, args):
    blocks = [(f, b) for f in args["files"] for b in corpus.file_blocks(f)]
    return {"blocks": [{"file": f, "loc": b.loc} for f, b in blocks]}, blocks


REGISTRY = {t.name: t for t in [
    Tool("search", "Find the best text chunks for a sub-question (hybrid keyword and vector search, reranked).",
         _obj({"query": S, "k": I}), _obj({"chunks": {"type": "array", "items": CHUNK}}), _search),
    Tool("search_file", "Find the best text chunks of one named file for the question.",
         _obj({"file": S, "query": S, "k": I}), _obj({"chunks": {"type": "array", "items": CHUNK}}), _search_file),
    Tool("run_sql", "Run one SELECT on the table store. SQLite refuses anything but SELECT.",
         _obj({"sql": S}), _obj({"columns": {"type": "array", "items": S}, "rows": I,
                                  "tables": {"type": "array", "items": S}}), _run_sql),
    Tool("load_files", "Load two files whole, for a comparison between versions.",
         _obj({"files": {"type": "array", "items": S}}),
         _obj({"blocks": {"type": "array", "items": _obj({"file": S, "loc": S})}}), _load_files),
]}


def dispatch(name, args, corpus, trace=None):
    """Run a registered tool. Returns (typed output, raw result for the pipeline). Raises ToolRefused for an
    unknown name or an input or output that fails its schema."""
    tool = REGISTRY.get(name)
    if tool is None:
        raise ToolRefused(f"'{name}' is not a registered tool")
    errs = validate(tool.input_schema, args)
    if errs:
        if trace:
            trace.step(f"tool: {name}", "tools.dispatch", args, None, schema="failed (input): " + "; ".join(errs))
        raise ToolRefused(f"input for '{name}' failed its schema: " + "; ".join(errs))
    out, raw = tool.fn(corpus, args)
    errs = validate(tool.output_schema, out)
    if errs:
        if trace:
            trace.step(f"tool: {name}", "tools.dispatch", args, out, schema="failed (output): " + "; ".join(errs))
        raise ToolRefused(f"output of '{name}' failed its schema: " + "; ".join(errs))
    if trace:
        trace.step(f"tool: {name}", "tools.dispatch", args, out, schema="passed (input and output)")
    return out, raw


def describe():
    return [{"name": t.name, "description": t.description, "input": t.input_schema, "output": t.output_schema}
            for t in REGISTRY.values()]
