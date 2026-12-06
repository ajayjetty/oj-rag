"""Audit log (enterprise edition): one line per answer, only ever appended (docs/TRACE.md).

Each line carries the hash of the line before it, so editing or removing any line breaks the chain, and
`verify` finds where. The log never stores the answer text or the evidence, only what was asked, who asked,
what was read and cited, and what it cost; the trace file holds the rest.
"""
import datetime
import getpass
import hashlib
import json
import os

DEFAULT_PATH = os.path.join(".ojrag", "audit.jsonl")
GENESIS = "0" * 64


def _hash(entry):
    body = {k: v for k, v in entry.items() if k != "hash"}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def _last_hash(path):
    if not os.path.exists(path):
        return GENESIS
    last = None
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                last = line
    return json.loads(last)["hash"] if last else GENESIS


def entry_from(result, corpus_root, user=None):
    """The audit line for one answer from `ask` (without the chain fields)."""
    ans = result.get("answer") or {}
    cited = set()
    for c in ans.get("claims", []) if isinstance(ans, dict) else []:
        cited |= set(c.get("evidence_ids", []))
    files = sorted({e["file"] for e in result.get("evidence", []) if e["id"] in cited})
    t = result.get("totals", {})
    answered = isinstance(ans, dict) and "answer" in ans
    return {
        "time_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
        "user": user or getpass.getuser(),
        "edition": result.get("trace", {}).get("edition"),
        "question": result.get("question"),
        "folder": os.path.abspath(corpus_root),
        "trace_id": result.get("trace", {}).get("id"),
        "files_cited": files,
        "models": sorted({c["model"] for c in result.get("ledger", [])}),
        "tokens_in": t.get("input_tokens", 0),
        "tokens_out": t.get("output_tokens", 0),
        "cost_usd": t.get("cost_usd", 0.0),
        "flags": len(ans.get("review_flags", [])) if isinstance(ans, dict) else 0,
        "answered": answered,
        "stopped": result.get("trace", {}).get("stopped"),
        "governance": {k: v for k, v in (result.get("trace", {}).get("governance") or {}).items()
                       if k in ("groups", "domains", "files_visible", "files_hidden")} or None,
    }


def append(entry, path=DEFAULT_PATH):
    """Append one line; it carries the previous line's hash and its own."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    entry = dict(entry)
    entry["prev_hash"] = _last_hash(path)
    entry["hash"] = _hash(entry)
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


def read(path=DEFAULT_PATH):
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(l) for l in f if l.strip()]


def verify(path=DEFAULT_PATH):
    """(True, n lines) when the chain is whole; (False, "line N: reason") at the first break."""
    prev = GENESIS
    n = 0
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate((l for l in f if l.strip()), 1):
            try:
                e = json.loads(line)
            except json.JSONDecodeError:
                return False, f"line {n}: not valid JSON"
            if e.get("prev_hash") != prev:
                return False, f"line {n}: does not follow the line before it (a line was removed, added or reordered)"
            if _hash(e) != e.get("hash"):
                return False, f"line {n}: its content was changed after it was written"
            prev = e["hash"]
    return True, n
