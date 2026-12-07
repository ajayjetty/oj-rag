"""Entity resolution across sources (docs/ENTITIES.md).

Mentions are found by structure: code-shaped identifiers, values of short text columns, email senders. Mentions
that are identical after normalising case, spaces and punctuation form one entity. Code never decides that two
different spellings are the same: it only lists them as proposals. People confirm merges in a reviewed file;
every merge and unmerge is appended to a log, so each can be traced and reversed.
"""
import datetime
import getpass
import json
import os
import re

CODE = re.compile(r"(?<![A-Za-z0-9])[A-Z]{1,5}-\d{2,6}[A-Z]?(?![A-Za-z0-9])")
EMAIL_FROM = re.compile(r"Email from (.*?) <[^@<>\s]+@([^>\s]+)>")
DATE = re.compile(r"\d{4}-\d{2}-\d{2}( \d{2}:\d{2}(:\d{2})?)?")
MAX_VALUES = 200


def norm(s):
    return " ".join(re.sub(r"[^\w\s]", " ", s.casefold()).split())


def mentions(corpus):
    """[{text, kind, role, file, loc}] for every mention in the corpus."""
    out = []
    for d in corpus.docs:
        for b in d.blocks:
            for m in CODE.findall(b.text):
                out.append({"text": m, "kind": "code", "role": "", "file": d.file, "loc": b.loc})
            em = EMAIL_FROM.search(b.heading or "")
            if em and b.loc == "message":
                name, domain = em.group(1).strip(), em.group(2)
                out.append({"text": name, "kind": "sender", "role": "email sender", "file": d.file, "loc": b.loc})
                out.append({"text": domain.split(".")[0], "kind": "domain", "role": "email domain",
                            "file": d.file, "loc": b.loc})
        for t in d.tables:
            from .tables import numeric_columns
            nums = numeric_columns(t)
            for c in t.columns:
                if c in nums:
                    continue
                vals = {}
                for r in t.rows:
                    v = r[c]
                    if v["text"]:
                        vals.setdefault(v["text"], v["cell"])
                if len(vals) > MAX_VALUES:
                    continue
                for text, cell in vals.items():
                    if DATE.fullmatch(text.strip()):
                        continue  # a date is a value, not an entity
                    kind = "code" if CODE.fullmatch(text.strip()) else "value"
                    out.append({"text": text, "kind": kind, "role": c, "file": d.file, "loc": cell})
    return out


def load_reviewed(path):
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {"merges": []}


def resolve(corpus, reviewed=None):
    """(entities, proposals). An entity: {key, names, kinds, roles, files, mentions}. Confirmed merges from the
    reviewed file join entities; proposals are pairs code suggests for a person to confirm."""
    groups = {}
    for m in mentions(corpus):
        k = norm(m["text"])
        if not k:
            continue
        g = groups.setdefault(k, {"key": k, "names": set(), "kinds": set(), "roles": set(), "files": set(), "mentions": []})
        g["names"].add(m["text"])
        g["kinds"].add(m["kind"])
        if m["role"]:
            g["roles"].add(m["role"])
        g["files"].add(m["file"])
        g["mentions"].append(m)
    merged_into = {}
    for mg in (reviewed or {}).get("merges", []):
        if mg.get("status") == "confirmed":
            for k in mg["from"]:
                merged_into[k] = mg["into"]
    entities = {}
    for k, g in groups.items():
        target = merged_into.get(k, k)
        e = entities.setdefault(target, {"key": target, "names": set(), "kinds": set(), "roles": set(),
                                         "files": set(), "mentions": [], "merged_from": []})
        for f in ("names", "kinds", "roles", "files"):
            e[f] |= g[f]
        e["mentions"] += g["mentions"]
        if target != k:
            e["merged_from"].append(k)
    proposals = []
    keys = sorted(k for k in entities if "code" not in entities[k]["kinds"])
    for a in keys:
        ta = a.split()
        for b in keys:
            tb = b.split()
            if a != b and len(ta) < len(tb) and tb[:len(ta)] == ta:
                proposals.append({"into": b, "from": [a], "why": f"'{a}' is the start of '{b}'"})
    out = []
    for e in entities.values():
        out.append({**e, "names": sorted(e["names"]), "kinds": sorted(e["kinds"]), "roles": sorted(e["roles"]),
                    "files": sorted(e["files"])})
    return sorted(out, key=lambda e: e["key"]), proposals


def _log(log_path, action, into, keys, user):
    os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
    line = {"time_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
            "user": user or getpass.getuser(), "action": action, "into": into, "keys": keys}
    with open(log_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(line, ensure_ascii=False) + "\n")
    return line


def merge(path, into, keys, user=None, log_path=None):
    """Confirm a merge of `keys` into `into` in the reviewed file; append it to the log."""
    data = load_reviewed(path)
    into, keys = norm(into), [norm(k) for k in keys]
    data["merges"].append({"into": into, "from": keys, "status": "confirmed",
                           "by": user or getpass.getuser(),
                           "at": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    return _log(log_path or path.replace(".json", "-log.jsonl"), "merge", into, keys, user)


def unmerge(path, key, user=None, log_path=None):
    """Reverse every confirmed merge that joined `key`: the merge stays in the file, marked reversed, and the
    reversal is appended to the log."""
    data = load_reviewed(path)
    key = norm(key)
    hit = []
    for mg in data["merges"]:
        if mg.get("status") == "confirmed" and (key in mg["from"] or key == mg["into"]):
            mg["status"] = "reversed"
            mg["reversed_at"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
            hit += mg["from"]
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    return _log(log_path or path.replace(".json", "-log.jsonl"), "unmerge", key, hit, user)


def catalog_lines(entities):
    """Entities found in two or more files, for the router's catalogue."""
    lines = []
    for e in entities:
        if len(e["files"]) >= 2:
            lines.append(f"- entity {e['names'][0]}: also written {', '.join(e['names'][1:]) or '(same)'}; "
                         f"in {', '.join(e['files'])}")
    return lines
