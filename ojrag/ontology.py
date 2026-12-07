"""Ontology layer: a starter generated from the corpus by structure, corrected by the business's experts in a
reviewed file (docs/ONTOLOGY.md).

Item ids are stable ("type:code:BW", "type:column:Customer", "relation:Invoice|Customer", "attr:...",
"term:..."), so regenerating can add new proposals without touching what experts edited, and can mark items no
longer found without deleting them.
"""
import json
import os
import re

from .entities import CODE, DATE, MAX_VALUES
from .tables import numeric_columns

STATUSES = ("proposed", "confirmed", "rejected")


def _key_column(t, nums):
    """The first text column whose values are all present and all different."""
    for c in t.columns:
        if c in nums:
            continue
        vals = [r[c]["text"] for r in t.rows]
        if vals and all(vals) and len(set(vals)) == len(vals):
            return c
    return None


def starter(corpus):
    """{id: item} found by structure. Each item: kind, name, examples, found_in, status "proposed"."""
    items = {}

    def add(iid, kind, name, file, example=None, **extra):
        it = items.setdefault(iid, {"kind": kind, "name": name, "examples": [], "found_in": [], "status": "proposed",
                                    **extra})
        if file not in it["found_in"]:
            it["found_in"].append(file)
        if example and example not in it["examples"] and len(it["examples"]) < 5:
            it["examples"].append(example)

    for d in corpus.docs:
        for b in d.blocks:
            for m in CODE.findall(b.text):
                fam = m.split("-")[0]
                add(f"type:code:{fam}", "type", f"{fam} code", d.file, m)
            if b.heading and b.loc.startswith("section: "):
                add(f"term:{b.heading}", "term", b.heading, d.file)
        for t in d.tables:
            nums = numeric_columns(t)
            key = _key_column(t, nums)
            for c in t.columns:
                add(f"term:{c}", "term", c, d.file)
                if c in nums:
                    if key:
                        add(f"attr:{key}|{c}", "attribute", f"{key} has {c}", d.file, of=key, attribute=c)
                    continue
                vals = [r[c]["text"] for r in t.rows if r[c]["text"]]
                distinct = list(dict.fromkeys(vals))
                if not distinct or len(distinct) > MAX_VALUES or all(DATE.fullmatch(v) for v in distinct):
                    continue
                for v in distinct:
                    if CODE.fullmatch(v):
                        add(f"type:code:{v.split('-')[0]}", "type", f"{v.split('-')[0]} code", d.file, v)
                add(f"type:column:{c}", "type", c, d.file, distinct[0])
                if key and c != key:
                    add(f"relation:{key}|{c}", "relation", f"{key} with {c}", d.file, of=key, to=c)
    return items


def load(path):
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {"about": "Reviewed ontology. Experts set status to confirmed or rejected, and may add label, "
                     "definition and synonyms to any item. Regenerating never overwrites these fields.",
            "items": {}}


EXPERT_FIELDS = ("status", "label", "definition", "synonyms")


def regenerate(corpus, path):
    """Merge a fresh starter into the reviewed file: new items are added as proposed; experts' fields are kept;
    items no longer found are marked, never removed. Returns counts."""
    data = load(path)
    fresh = starter(corpus)
    added = updated = gone = 0
    for iid, it in fresh.items():
        old = data["items"].get(iid)
        if old is None:
            data["items"][iid] = it
            added += 1
        else:
            for k, v in it.items():
                if k not in EXPERT_FIELDS:
                    old[k] = v
            old.pop("not_found_in_corpus", None)
            updated += 1
    for iid, old in data["items"].items():
        if iid not in fresh and not old.get("not_found_in_corpus"):
            old["not_found_in_corpus"] = True
            gone += 1
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
    return {"added": added, "kept": updated, "marked_not_found": gone, "items": len(data["items"])}


def catalog_lines(path):
    """Confirmed items, for the router's catalogue: types with label and synonyms, relations, attributes."""
    data = load(path)
    lines = []
    for iid, it in sorted(data["items"].items()):
        if it.get("status") != "confirmed" or it.get("not_found_in_corpus"):
            continue
        label = it.get("label") or it["name"]
        syn = it.get("synonyms") or []
        extra = (f"; also called {', '.join(syn)}" if syn else "") + (f"; {it['definition']}" if it.get("definition") else "")
        lines.append(f"- {it['kind']} {label}{extra}")
    return lines
