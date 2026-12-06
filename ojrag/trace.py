"""Run trace: every answer records each step it took, in a file a person can read (docs/TRACE.md).

A step holds: number, name, component, model and effort, typed input, typed output, schema check, sources,
tokens, cost and time. Every model output is checked against its JSON schema here, by code, before it is used;
a failed check stops that step.
"""
import datetime
import hashlib
import json
import os

DEFAULT_DIR = os.path.join(".ojrag", "traces")


# ------------------------------------------------------------------ schema check
def validate(schema, obj, path="$"):
    """Errors (a list of strings) for `obj` against the subset of JSON Schema the agents use: object with
    properties, required and additionalProperties false; array with items; string (with enum); integer;
    boolean. An empty list means the check passed."""
    t = schema.get("type")
    errs = []
    if t == "object":
        if not isinstance(obj, dict):
            return [f"{path}: expected an object, got {type(obj).__name__}"]
        props = schema.get("properties", {})
        for k in schema.get("required", []):
            if k not in obj:
                errs.append(f"{path}: missing field '{k}'")
        if schema.get("additionalProperties") is False:
            errs += [f"{path}: unexpected field '{k}'" for k in obj if k not in props]
        for k, sub in props.items():
            if k in obj:
                errs += validate(sub, obj[k], f"{path}.{k}")
    elif t == "array":
        if not isinstance(obj, list):
            return [f"{path}: expected a list, got {type(obj).__name__}"]
        for i, item in enumerate(obj):
            errs += validate(schema.get("items", {}), item, f"{path}[{i}]")
    elif t == "string":
        if not isinstance(obj, str):
            return [f"{path}: expected text, got {type(obj).__name__}"]
        if "enum" in schema and obj not in schema["enum"]:
            errs.append(f"{path}: '{obj}' is not one of {schema['enum']}")
    elif t == "integer":
        if not isinstance(obj, int) or isinstance(obj, bool):
            errs.append(f"{path}: expected a whole number, got {type(obj).__name__}")
    elif t == "boolean":
        if not isinstance(obj, bool):
            errs.append(f"{path}: expected true or false, got {type(obj).__name__}")
    return errs


# ------------------------------------------------------------------ trace object
class Trace:
    def __init__(self, question, edition):
        now = datetime.datetime.now(datetime.timezone.utc)
        digest = hashlib.sha256(f"{question}|{now.isoformat()}".encode()).hexdigest()[:6]
        self.id = now.strftime("%Y%m%dT%H%M%S") + "-" + digest
        self.data = {"id": self.id, "time_utc": now.isoformat(timespec="seconds"), "question": question,
                     "edition": edition, "steps": [], "stopped": None}

    def step(self, name, component, input, output=None, model="none", effort=None, schema="not applicable",
             sources=None, call=None, ms=None):
        """Record one step. `call` is the ledger entry of its model call (tokens, cost, time), if any."""
        s = {"n": len(self.data["steps"]) + 1, "name": name, "component": component, "model": model,
             "effort": effort, "input": input, "output": output, "schema_check": schema,
             "sources": sources or []}
        if call:
            s.update({"tokens_in": call["input_tokens"], "tokens_out": call["output_tokens"],
                      "cost_usd": round(call["cost_usd"], 6), "ms": round(call["ms"], 1),
                      "estimated": call.get("estimated", False)})
        elif ms is not None:
            s["ms"] = round(ms, 1)
        self.data["steps"].append(s)
        return s

    def stop(self, reason):
        self.data["stopped"] = reason

    def __getitem__(self, k):
        return self.data[k]

    def __setitem__(self, k, v):
        self.data[k] = v

    def get(self, k, default=None):
        return self.data.get(k, default)


def schema_result(errors, dry_run=False):
    if dry_run:
        return "not applicable (dry run: nothing was sent)"
    return "passed" if not errors else "failed: " + "; ".join(errors[:5])


# ------------------------------------------------------------------ files
def save(trace_data, directory=DEFAULT_DIR):
    os.makedirs(directory, exist_ok=True)
    path = os.path.join(directory, f"{trace_data['id']}.json")
    with open(path, "w") as f:
        json.dump(trace_data, f, indent=1, default=str)
    return path


def load(trace_id, directory=DEFAULT_DIR):
    with open(os.path.join(directory, f"{trace_id}.json")) as f:
        return json.load(f)


def list_ids(directory=DEFAULT_DIR):
    if not os.path.isdir(directory):
        return []
    return sorted(f[:-5] for f in os.listdir(directory) if f.endswith(".json"))


def _short(v, n=300):
    s = v if isinstance(v, str) else json.dumps(v, default=str)
    return s if len(s) <= n else s[:n] + f" ... ({len(s)} characters in the file)"


def render(t):
    """The trace in plain words."""
    lines = [f"Trace {t['id']}  ({t['time_utc']})", f"Question: {t['question']}", f"Edition: {t['edition']}"]
    if t.get("stopped"):
        lines.append(f"STOPPED: {t['stopped']}")
    total_cost = sum(s.get("cost_usd", 0) for s in t["steps"])
    total_in = sum(s.get("tokens_in", 0) for s in t["steps"])
    total_out = sum(s.get("tokens_out", 0) for s in t["steps"])
    for s in t["steps"]:
        lines.append("")
        model = s["model"] + (f", effort {s['effort']}" if s.get("effort") else "")
        lines.append(f"Step {s['n']}: {s['name']}  [{s['component']}; model: {model}]")
        lines.append(f"  in:     {_short(s['input'])}")
        lines.append(f"  out:    {_short(s['output'])}")
        lines.append(f"  schema: {s['schema_check']}")
        if s.get("sources"):
            lines.append(f"  sources: {', '.join(s['sources'][:12])}" + (" ..." if len(s["sources"]) > 12 else ""))
        if "tokens_in" in s:
            est = " (estimated)" if s.get("estimated") else ""
            lines.append(f"  tokens: {s['tokens_in']} in, {s['tokens_out']} out{est}; cost ${s['cost_usd']:.4f}; {s['ms']} ms")
    lines.append("")
    lines.append(f"Total: {total_in} tokens in, {total_out} out, ${total_cost:.4f}")
    return "\n".join(lines)
