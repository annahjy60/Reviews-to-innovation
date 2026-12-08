#!/usr/bin/env python3
"""Build an evidence pack for one category + brand: stats, competitor comparison, product lineup,
and stratified review samples to read for pain points.

  mine.py --category "Dogs > Food" --brand "Blue Buffalo" --out evidence/dog-food-blue-buffalo
Options: --since 2019 (samples drawn from this year on; stats cover all years) --sample 120 --chars 600
"""
import argparse, json, os
from common import connect, build_slice, rows, md_table, clean

ap = argparse.ArgumentParser()
ap.add_argument("--category", action="append", required=True)
ap.add_argument("--brand", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--since", type=int, default=2019, help="sample reviews from this year on")
ap.add_argument("--sample", type=int, default=120, help="negative reviews per side (brand / competitors)")
ap.add_argument("--positive", type=int, default=50, help="positive reviews per side")
ap.add_argument("--chars", type=int, default=600)
ap.add_argument("--brand-in-title", action="store_true")
ap.add_argument("--db")
a = ap.parse_args()

con = connect(a.db)
total, brand_n = build_slice(con, a.category, a.brand, include_title=a.brand_in_title)
if not total:
    raise SystemExit("No reviews matched. Run explore.py categories to find the right category string.")
if not brand_n:
    raise SystemExit("Category matched but no reviews for that brand. Run explore.py brands to check the brand name.")

os.makedirs(a.out, exist_ok=True)
md, pack = [], {"category": a.category, "brand": a.brand, "reviews": total, "brand_reviews": brand_n}
md.append(f"# Evidence pack — {' / '.join(a.category)} — brand: {a.brand}\n")
md.append(f"{total:,} reviews in category, {brand_n:,} for the brand. Samples drawn from {a.since}+; stats cover all years.\n")

def section(title, sql, params=None, key=None):
    cols, data = rows(con, sql, params)
    md.append(f"## {title}\n\n{md_table(cols, data)}\n")
    if key: pack[key] = [dict(zip(cols, r)) for r in data]

section("Matched categories", """
    SELECT category_path, count(DISTINCT parent_asin) products, count(*) reviews, round(avg(rating),2) avg_rating
    FROM slice GROUP BY 1 ORDER BY reviews DESC""", key="categories")

section("Category by year (all brands)", """
    SELECT review_year, count(*) reviews, round(avg(rating),2) avg_rating,
           round(100.0*sum((rating<=2)::INT)/count(*),1) pct_1_2_star,
           round(100.0*sum(is_brand::INT)/count(*),1) brand_share_of_reviews_pct,
           round(avg(CASE WHEN is_brand THEN rating END),2) brand_avg_rating,
           round(avg(CASE WHEN NOT is_brand THEN rating END),2) competitor_avg_rating
    FROM slice WHERE review_year >= 2012 GROUP BY 1 ORDER BY 1""", key="by_year")

section("Brands in category (top 15 by review volume; target brand marked *)", """
    SELECT CASE WHEN is_brand THEN '* ' || brand ELSE brand END AS brand, count(DISTINCT parent_asin) products,
           count(*) reviews, round(avg(rating),2) avg_rating,
           round(100.0*sum((rating<=2)::INT)/count(*),1) pct_1_2_star,
           round(100.0*sum((rating=5)::INT)/count(*),1) pct_5_star
    FROM slice GROUP BY brand, is_brand ORDER BY reviews DESC LIMIT 15""", key="brands")

section("Brand product lineup (by review volume)", """
    SELECT product_title, price, average_rating AS amazon_avg, rating_number AS amazon_ratings,
           count(*) reviews_in_data, round(avg(rating),2) avg_in_data,
           round(100.0*sum((rating<=2)::INT)/count(*),1) pct_1_2_star
    FROM slice WHERE is_brand GROUP BY ALL ORDER BY reviews_in_data DESC LIMIT 30""", key="brand_products")

section("Top competitor products (by review volume)", """
    SELECT product_title, brand, price, round(avg(rating),2) avg_in_data, count(*) reviews_in_data,
           round(100.0*sum((rating<=2)::INT)/count(*),1) pct_1_2_star
    FROM slice WHERE NOT is_brand GROUP BY ALL ORDER BY reviews_in_data DESC LIMIT 25""", key="competitor_products")

def reviews_block(title, where, n, key):
    # half by helpfulness (what resonated with other shoppers), half random (representative)
    half = n // 2
    sql = f"""
    WITH pool AS (SELECT * FROM slice WHERE {where} AND review_year >= ? AND length(text) > 40),
         helpful AS (SELECT * FROM pool ORDER BY helpful_vote DESC, review_date DESC LIMIT {half}),
         rnd AS (SELECT * FROM pool WHERE parent_asin NOT IN (SELECT parent_asin FROM helpful) OR random() < 0.5
                 ORDER BY random() LIMIT {n - half})
    SELECT DISTINCT ON (review_title, text) rating, review_year, helpful_vote, brand, product_title, review_title, text
    FROM (SELECT * FROM helpful UNION ALL SELECT * FROM rnd) ORDER BY review_title, text, helpful_vote DESC"""
    cols, data = rows(con, sql, [a.since])
    md.append(f"## {title} ({len(data)} reviews)\n")
    items = []
    for rating, yr, hv, brand, ptitle, rtitle, text in data:
        items.append({"rating": rating, "year": yr, "helpful": hv, "brand": brand,
                      "product": clean(ptitle, 80), "title": clean(rtitle, 120), "text": clean(text, a.chars)})
        md.append(f"- [{rating}★ {yr} hv{hv}] {clean(brand, 30)} — {clean(ptitle, 70)}\n  **{clean(rtitle, 120)}** {clean(text, a.chars)}")
    md.append("")
    pack[key] = items

reviews_block("BRAND — negative reviews (1–3★)", "is_brand AND rating <= 3", a.sample, "brand_negative")
reviews_block("COMPETITORS — negative reviews (1–3★)", "NOT is_brand AND rating <= 3", a.sample, "competitor_negative")
reviews_block("BRAND — positive reviews (5★)", "is_brand AND rating = 5", a.positive, "brand_positive")
reviews_block("COMPETITORS — positive reviews (5★)", "NOT is_brand AND rating = 5", a.positive, "competitor_positive")

with open(os.path.join(a.out, "pack.md"), "w") as f: f.write("\n".join(md))
with open(os.path.join(a.out, "pack.json"), "w") as f: json.dump(pack, f, indent=1, default=str)
print(f"wrote {a.out}/pack.md and pack.json — {total:,} category reviews, {brand_n:,} brand reviews")
