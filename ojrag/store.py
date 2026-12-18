"""Stored index with content-hash freshness (docs/FRESHNESS.md).

Layout under the index folder, JSON only:
  manifest.json                    every file: sha256, size, mtime, removed mark
  docs/<sha256>.json               a file's parsed blocks and typed tables, by content hash
  features/<model id>/<xx>.json    search features per text piece, by the piece's sha256 (sharded by prefix)
Nothing is deleted: a file gone from the folder is marked removed; its stored parse stays.
"""
import dataclasses
import hashlib
import json
import os
from collections import Counter

from .ingest import READERS, Block, Doc, Table
from .search import MODEL_ID

DEFAULT_DIR = os.path.join(".ojrag", "index")


def file_sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _doc_to_json(d):
    return {"file": d.file, "kind": d.kind, "sha256": d.sha256,
            "blocks": [dataclasses.asdict(b) for b in d.blocks],
            "tables": [dataclasses.asdict(t) for t in d.tables]}


def _doc_from_json(j):
    d = Doc(j["file"], j["kind"], [Block(**b) for b in j["blocks"]], [Table(**t) for t in j["tables"]])
    d.sha256 = j.get("sha256", "")
    return d


def index_dir_for(root, base=DEFAULT_DIR):
    return os.path.join(base, hashlib.sha256(os.path.abspath(root).encode()).hexdigest()[:12])


class FeatureCache:
    """Search features per text piece, keyed by sha256 of the piece's text, under one search-model id."""

    def __init__(self, directory, model_id=MODEL_ID):
        self.dir = os.path.join(directory, "features", model_id)
        self.shards, self.dirty = {}, set()

    def _shard(self, key):
        p = key[:2]
        if p not in self.shards:
            path = os.path.join(self.dir, f"{p}.json")
            if os.path.exists(path):
                with open(path, encoding="utf-8") as f:
                    self.shards[p] = json.load(f)
            else:
                self.shards[p] = {}
        return p, self.shards[p]

    def get(self, text):
        key = hashlib.sha256(text.encode()).hexdigest()
        _, sh = self._shard(key)
        hit = sh.get(key)
        return None if hit is None else (Counter(hit[0]), Counter(hit[1]))

    def put(self, text, value):
        key = hashlib.sha256(text.encode()).hexdigest()
        p, sh = self._shard(key)
        sh[key] = [dict(value[0]), dict(value[1])]
        self.dirty.add(p)

    def flush(self):
        os.makedirs(self.dir, exist_ok=True)
        for p in self.dirty:
            with open(os.path.join(self.dir, f"{p}.json"), "w", encoding="utf-8") as f:
                json.dump(self.shards[p], f)
        self.dirty = set()


class Store:
    def __init__(self, root, directory=None, model_id=MODEL_ID):
        self.root = root
        self.dir = directory or index_dir_for(root)
        self.model_id = model_id
        self.features = FeatureCache(self.dir, model_id)

    def _manifest_path(self):
        return os.path.join(self.dir, "manifest.json")

    def manifest(self):
        if os.path.exists(self._manifest_path()):
            with open(self._manifest_path(), encoding="utf-8") as f:
                return json.load(f)
        return {"root": os.path.abspath(self.root), "files": {}}

    def update(self):
        """(docs, stats). Parses only new or changed files; loads the rest from the store."""
        from .ingest import ingest_one
        man = self.manifest()
        os.makedirs(os.path.join(self.dir, "docs"), exist_ok=True)
        stats = {"parsed": 0, "loaded": 0, "removed": 0}
        seen, docs = set(), []
        for dirpath, dirnames, files in sorted(os.walk(self.root)):
            dirnames[:] = sorted(d for d in dirnames if d != ".ojrag")
            for fn in sorted(files):
                ext = os.path.splitext(fn)[1].lower()
                if ext not in READERS:
                    continue
                path = os.path.join(dirpath, fn)
                rel = os.path.relpath(path, self.root).replace("\\", "/")
                seen.add(rel)
                sha = file_sha256(path)
                parsed = os.path.join(self.dir, "docs", f"{sha}.json")
                entry = man["files"].get(rel)
                if entry and entry.get("sha256") == sha and not entry.get("removed") and os.path.exists(parsed):
                    with open(parsed, encoding="utf-8") as f:
                        d = _doc_from_json(json.load(f))
                    d.file = rel
                    stats["loaded"] += 1
                else:
                    d = ingest_one(path, rel)
                    d.sha256 = sha
                    with open(parsed, "w", encoding="utf-8") as f:
                        json.dump(_doc_to_json(d), f)
                    stats["parsed"] += 1
                st = os.stat(path)
                man["files"][rel] = {"sha256": sha, "size": st.st_size, "mtime": st.st_mtime, "removed": False}
                docs.append(d)
        for rel, entry in man["files"].items():
            if rel not in seen and not entry.get("removed"):
                entry["removed"] = True  # marked, never deleted; its stored parse stays
                stats["removed"] += 1
        with open(self._manifest_path(), "w", encoding="utf-8") as f:
            json.dump(man, f, indent=1)
        return docs, stats
