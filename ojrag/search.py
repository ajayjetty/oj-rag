"""Hybrid search: BM25 keyword search, a TF-IDF vector over words and character 3-grams, reciprocal rank
fusion, and a free rerank. Pure Python, no model, no cost.

The vector here is lexical (words and letter groups), not a neural embedding. A neural embedding is a paid
run and is reported apart.
"""
import math
import re
from collections import Counter, defaultdict

TOKEN = re.compile(r"[a-z0-9]+(?:[-.][a-z0-9]+)*")
RRF_K = 60
RERANK_WEIGHT = 0.02   # one exact code or number match is worth a bit more than one rank-1 RRF score (1/61)


def tokens(text):
    out = []
    for t in TOKEN.findall(text.lower()):
        out.append(t)
        if "-" in t or "." in t:
            out += [p for p in re.split(r"[-.]", t) if p]
    return out


def exact_terms(question):
    """Terms in the question that carry a digit (codes, figures, dates). Used by the free rerank."""
    return {t for t in TOKEN.findall(question.lower()) if any(ch.isdigit() for ch in t)}


MODEL_ID = "tfidf-v1"  # the search model's id; stored features are kept per id (docs/FRESHNESS.md)


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75, tf=None):
        self.k1, self.b = k1, b
        self.tf = tf if tf is not None else [Counter(tokens(d)) for d in docs]
        self.len = [sum(c.values()) for c in self.tf]
        self.avg = sum(self.len) / max(1, len(self.len))
        df = Counter()
        for c in self.tf:
            df.update(c.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def scores(self, q):
        qt = tokens(q)
        out = []
        for i, c in enumerate(self.tf):
            s = 0.0
            for t in qt:
                f = c.get(t)
                if f:
                    s += self.idf[t] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * self.len[i] / self.avg))
            out.append(s)
        return out


def features(text):
    f = Counter()
    for w in tokens(text):
        f["w:" + w] += 1
        pw = f"#{w}#"
        for i in range(len(pw) - 2):
            f["c:" + pw[i:i + 3]] += 1
    return f


class TfidfVector:
    def __init__(self, docs, raw=None):
        raw = raw if raw is not None else [features(d) for d in docs]
        df = Counter()
        for r in raw:
            df.update(r.keys())
        n = len(docs)
        self.idf = {t: math.log((1 + n) / (1 + f)) + 1 for t, f in df.items()}
        self.vecs = [self._vec(r) for r in raw]

    def _vec(self, raw):
        v = {t: (1 + math.log(c)) * self.idf.get(t, 0.0) for t, c in raw.items() if t in self.idf}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    def scores(self, q):
        qv = self._vec(features(q))
        return [sum(x * v.get(t, 0.0) for t, x in qv.items()) for v in self.vecs]


def ranked(scores):
    return sorted((i for i, s in enumerate(scores) if s > 0), key=lambda i: -scores[i])


class Index:
    def __init__(self, units, cache=None):
        """`cache` (optional): a FeatureCache. Pieces whose text hash is in it reuse their stored words and letter
        groups; only new pieces are computed. Collection-wide weights are always recalculated."""
        self.units = units
        texts = [u.index_text for u in units]
        if cache is None:
            self.bm25 = BM25(texts)
            self.vec = TfidfVector(texts)
            self.computed, self.reused = len(texts), 0
            return
        tfs, raws = [], []
        self.computed = self.reused = 0
        for t in texts:
            hit = cache.get(t)
            if hit is None:
                hit = (Counter(tokens(t)), features(t))
                cache.put(t, hit)
                self.computed += 1
            else:
                self.reused += 1
            tfs.append(hit[0])
            raws.append(hit[1])
        cache.flush()
        self.bm25 = BM25(texts, tf=tfs)
        self.vec = TfidfVector(texts, raw=raws)

    def search(self, q, mode, k, pool=20):
        """mode: bm25 | vector | hybrid | hybrid+rerank. Returns units, de-duplicated by what is read
        (parent-child children with the same parent count once)."""
        if mode == "bm25":
            order = ranked(self.bm25.scores(q))
            fused = {i: 1.0 / (RRF_K + r) for r, i in enumerate(order, 1)}
        elif mode == "vector":
            order = ranked(self.vec.scores(q))
            fused = {i: 1.0 / (RRF_K + r) for r, i in enumerate(order, 1)}
        else:
            fused = defaultdict(float)
            for order in (ranked(self.bm25.scores(q)), ranked(self.vec.scores(q))):
                for r, i in enumerate(order[:pool * 5], 1):
                    fused[i] += 1.0 / (RRF_K + r)
            if mode == "hybrid+rerank":
                terms = exact_terms(q)
                top = sorted(fused, key=lambda i: -fused[i])[:max(pool, k)]  # review 15: never fewer than k
                fused = {i: fused[i] + RERANK_WEIGHT * sum(1 for t in terms if t in self.units[i].index_text.lower())
                         for i in top}
        out, seen = [], set()
        for i in sorted(fused, key=lambda i: -fused[i]):
            key = self.units[i].uid.split("|parent=")[-1]
            if key in seen:
                continue
            seen.add(key)
            out.append(self.units[i])
            if len(out) == k:
                break
        return out
