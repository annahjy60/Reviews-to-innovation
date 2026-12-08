#!/usr/bin/env python3
"""Cut a small, shareable slice out of the full Amazon Reviews'23 files.

Keeps only products whose category path contains one of the --category strings,
then keeps only the reviews of those products. Output uses the original JSON Lines
format, so build_index.py loads it unchanged.

  make_sample.py --reviews Pet_Supplies.jsonl.gz --meta meta_Pet_Supplies.jsonl.gz \
      --category "Dogs > Food" --since 2022 --out data/sample/dog_food

Writes <out>_reviews.jsonl.gz and <out>_meta.jsonl.gz. Standard library only.
"""
import argparse, gzip, json, os

ap = argparse.ArgumentParser()
ap.add_argument("--reviews", required=True)
ap.add_argument("--meta", required=True)
ap.add_argument("--category", action="append", required=True, help="case-insensitive substring of the category path")
ap.add_argument("--since", type=int, default=0, help="keep reviews from this year on (0 = all)")
ap.add_argument("--max-reviews", type=int, default=0, help="stop after this many reviews (0 = no cap)")
ap.add_argument("--out", required=True, help="output path prefix")
a = ap.parse_args()

wanted = [c.lower() for c in a.category]
os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)

asins = set()
with gzip.open(a.meta, "rt", encoding="utf-8") as f, gzip.open(a.out + "_meta.jsonl.gz", "wt", encoding="utf-8") as out:
    for line in f:
        item = json.loads(line)
        path = " > ".join(item.get("categories") or []).lower()
        if any(w in path for w in wanted):
            asins.add(item["parent_asin"])
            out.write(line)
print(f"products kept: {len(asins):,}")

min_ts = 0
if a.since:
    import datetime
    min_ts = int(datetime.datetime(a.since, 1, 1).timestamp() * 1000)
n = 0
with gzip.open(a.reviews, "rt", encoding="utf-8") as f, gzip.open(a.out + "_reviews.jsonl.gz", "wt", encoding="utf-8") as out:
    for line in f:
        r = json.loads(line)
        if r.get("parent_asin") in asins and r.get("timestamp", 0) >= min_ts:
            out.write(line)
            n += 1
            if a.max_reviews and n >= a.max_reviews:
                break
print(f"reviews kept: {n:,}")
print(f"wrote {a.out}_meta.jsonl.gz and {a.out}_reviews.jsonl.gz")
