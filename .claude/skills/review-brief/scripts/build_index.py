#!/usr/bin/env python3
"""One-time: load the raw review dump + product metadata into a DuckDB file.

Usage: build_index.py --reviews Pet_Supplies.jsonl.gz --meta meta_Pet_Supplies.jsonl.gz --db reviews.duckdb
--reviews and --meta also accept a quoted glob for files split into parts,
e.g. "data/sample/dog_food_reviews_part*.jsonl.gz". Re-running replaces the tables. Takes about a minute for ~17M reviews on a laptop; the sample loads in seconds.
"""
import argparse, os, time
import duckdb

ap = argparse.ArgumentParser()
ap.add_argument("--reviews", required=True)
ap.add_argument("--meta", required=True)
ap.add_argument("--db", required=True)
ap.add_argument("--memory", default="8GB")
a = ap.parse_args()

t0 = time.time()
con = duckdb.connect(a.db)
con.execute(f"SET memory_limit='{a.memory}'")
con.execute(f"SET temp_directory='{os.path.abspath(a.db)}.tmp'")
con.execute("SET preserve_insertion_order=false")

print("loading products...", flush=True)
con.execute("""
CREATE OR REPLACE TABLE products AS
SELECT
  parent_asin,
  title,
  main_category,
  categories,
  array_to_string(categories, ' > ')                          AS category_path,
  categories[2]                                               AS category_l2,
  categories[3]                                               AS category_l3,
  categories[4]                                               AS category_l4,
  coalesce(nullif(trim(json_extract_string(details, '$.Brand')), ''), store) AS brand,
  store,
  try_cast(price AS DOUBLE)                                   AS price,
  average_rating,
  rating_number,
  features,
  description
FROM read_ndjson(?, columns={
    main_category:'VARCHAR', title:'VARCHAR', average_rating:'DOUBLE', rating_number:'INTEGER',
    features:'VARCHAR[]', description:'VARCHAR[]', price:'VARCHAR', store:'VARCHAR',
    categories:'VARCHAR[]', details:'JSON', parent_asin:'VARCHAR'},
  maximum_object_size=33554432, ignore_errors=true)
""", [a.meta])
print("  products:", con.execute("select count(*) from products").fetchone()[0], f"({time.time()-t0:.0f}s)", flush=True)

print("loading reviews...", flush=True)
con.execute("""
CREATE OR REPLACE TABLE reviews AS
SELECT
  rating::TINYINT                                  AS rating,
  title,
  text,
  asin,
  parent_asin,
  user_id,
  to_timestamp(timestamp / 1000)::DATE              AS review_date,
  year(to_timestamp(timestamp / 1000))::SMALLINT    AS review_year,
  helpful_vote,
  verified_purchase
FROM read_ndjson(?, columns={
    rating:'DOUBLE', title:'VARCHAR', text:'VARCHAR', asin:'VARCHAR', parent_asin:'VARCHAR',
    user_id:'VARCHAR', timestamp:'BIGINT', helpful_vote:'INTEGER', verified_purchase:'BOOLEAN'},
  maximum_object_size=33554432, ignore_errors=true)
""", [a.reviews])
print("  reviews:", con.execute("select count(*) from reviews").fetchone()[0], f"({time.time()-t0:.0f}s)", flush=True)

print("building indexes...", flush=True)
con.execute("CREATE INDEX IF NOT EXISTS idx_products_pa ON products(parent_asin)")
con.execute("CREATE INDEX IF NOT EXISTS idx_reviews_pa ON reviews(parent_asin)")
con.execute("CHECKPOINT")
con.close()
print(f"done in {time.time()-t0:.0f}s -> {a.db}")
