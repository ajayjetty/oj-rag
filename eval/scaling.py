"""Free scaling measurement (docs/SCALING.md): how build time, search time, SQL time, memory and disk grow with
the size of the corpus. No model is called.

Run one size per process (so peak memory is per size):
    python3 eval/scaling.py <k> <out.jsonl>
k copies of the test corpus are made in a temporary folder (k x 20 files); one CSV of k x 3,223 retail rows is
also measured on its own, as one big table.
"""
import json
import os
import resource
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
sys.path.insert(0, ROOT)

from ojrag.agents import Corpus  # noqa: E402
from ojrag.store import Store  # noqa: E402

QUESTIONS = ["lock nut BW-1005 price", "notice period Thornbury contract", "total net sales France",
             "supplier insurance policy version 2", "excess on the scanned price list"]


def ms(t):
    return round((time.perf_counter() - t) * 1000, 1)


def du(path):
    return sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(path) for f in fs)


def main():
    k, out = int(sys.argv[1]), sys.argv[2]
    src = os.path.join(ROOT, "corpus", "sources")
    rec = {"copies": k}
    with tempfile.TemporaryDirectory() as d:
        corpus = os.path.join(d, "corpus")
        for i in range(k):
            shutil.copytree(src, os.path.join(corpus, f"copy{i:03d}"))
        rec["files"] = sum(len(fs) for _, _, fs in os.walk(corpus))
        rec["corpus_bytes"] = du(corpus)

        t = time.perf_counter()
        c = Corpus(corpus)
        rec["build_ms_no_store"] = ms(t)
        rec["text_pieces"] = len(c.units)
        rec["tables"] = len(c.tables)
        rec["table_rows"] = sum(len(x.rows) for x in c.tables)
        times = []
        for q in QUESTIONS:
            t = time.perf_counter()
            c.index.search(q, "hybrid+rerank", 5)
            times.append(ms(t))
        rec["search_ms_per_query"] = round(sum(times) / len(times), 1)
        name = next(n for n, x in zip(c.table_names, c.tables) if x.file.endswith("online-retail-2009-12-01.csv"))
        t = time.perf_counter()
        c.run_sql(f'SELECT ROUND(SUM("Quantity" * "Price"), 2) FROM "{name}" WHERE "Country" = \'France\'')
        rec["sql_ms_one_table"] = ms(t)
        del c

        ix = os.path.join(d, "index")
        t = time.perf_counter()
        Corpus(corpus, store=Store(corpus, ix))
        rec["build_ms_store_first"] = ms(t)
        mail = os.path.join(corpus, "copy000", "email", "2026-11-12-quorrin-price-correction.eml")
        with open(mail, "a") as f:
            f.write("\nP.S. Changed for the scaling test.\n")
        t = time.perf_counter()
        c2 = Corpus(corpus, store=Store(corpus, ix))
        rec["build_ms_store_one_change"] = ms(t)
        rec["store_parsed_after_one_change"] = c2.store_stats["parsed"]
        rec["store_bytes"] = du(ix)
        del c2

        big = os.path.join(d, "big")
        os.makedirs(big)
        with open(os.path.join(src, "erp", "online-retail-2009-12-01.csv")) as f:
            header, *rows = f.read().splitlines()
        with open(os.path.join(big, "retail.csv"), "w") as f:
            f.write(header + "\n")
            for _ in range(k):
                f.write("\n".join(rows) + "\n")
        t = time.perf_counter()
        cb = Corpus(big)
        rec["big_table_rows"] = len(cb.tables[0].rows)
        rec["big_table_build_ms"] = ms(t)
        t = time.perf_counter()
        cb.run_sql(f'SELECT ROUND(SUM("Quantity" * "Price"), 2) FROM "{cb.table_names[0]}" WHERE "Country" = \'France\'')
        rec["big_table_sum_ms"] = ms(t)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    rec["peak_memory_mb"] = round(peak / (1024 * 1024) if sys.platform == "darwin" else peak / 1024, 1)
    with open(out, "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps(rec))


if __name__ == "__main__":
    main()
