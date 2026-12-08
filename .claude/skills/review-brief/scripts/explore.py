#!/usr/bin/env python3
"""Map plain-language inputs to the dataset's category paths and brand names.

  explore.py categories --match "dogs > food"     # category paths containing "dogs > food", with review counts
  explore.py brands --category "Dogs > Food" [--match blue] [--top 30]
  explore.py products --category "..." --brand "Blue Buffalo"   # the brand's product lineup
"""
import argparse
from common import connect, category_predicate, brand_predicate, rows, md_table

ap = argparse.ArgumentParser()
ap.add_argument("what", choices=["categories", "brands", "products"])
ap.add_argument("--match", default="")
ap.add_argument("--category", action="append", default=[])
ap.add_argument("--brand", default="")
ap.add_argument("--top", type=int, default=40)
ap.add_argument("--db")
a = ap.parse_args()
con = connect(a.db)

if a.what == "categories":
    cols, data = rows(con, """
        SELECT p.category_path, count(DISTINCT p.parent_asin) AS products, count(r.parent_asin) AS reviews,
               round(avg(r.rating), 2) AS avg_rating
        FROM products p LEFT JOIN reviews r USING (parent_asin)
        WHERE p.category_path ILIKE ?
        GROUP BY 1 ORDER BY reviews DESC LIMIT ?""", [f"%{a.match}%", a.top])
    print(md_table(cols, data))

elif a.what == "brands":
    if not a.category: ap.error("--category required")
    cat_sql, params = category_predicate(a.category)
    extra = ""
    if a.match:
        extra = "AND (p.brand ILIKE ? OR p.store ILIKE ?)"; params += [f"%{a.match}%"] * 2
    cols, data = rows(con, f"""
        SELECT p.brand, count(DISTINCT p.parent_asin) AS products, count(r.parent_asin) AS reviews,
               round(avg(r.rating), 2) AS avg_rating,
               round(100.0 * sum((r.rating <= 2)::INT) / nullif(count(r.parent_asin), 0), 1) AS pct_1_2_star,
               max(r.review_year) AS last_review_year
        FROM products p JOIN reviews r USING (parent_asin)
        WHERE {cat_sql} {extra}
        GROUP BY 1 ORDER BY reviews DESC LIMIT ?""", params + [a.top])
    print(md_table(cols, data))

else:
    if not (a.category and a.brand): ap.error("--category and --brand required")
    cat_sql, params = category_predicate(a.category)
    br_sql, bparams = brand_predicate(a.brand)
    cols, data = rows(con, f"""
        SELECT p.title, p.brand, p.category_path, p.price, p.average_rating, p.rating_number,
               count(r.parent_asin) AS reviews_in_data, round(avg(r.rating), 2) AS avg_in_data
        FROM products p LEFT JOIN reviews r USING (parent_asin)
        WHERE {cat_sql} AND {br_sql}
        GROUP BY ALL ORDER BY reviews_in_data DESC LIMIT ?""", params + bparams + [a.top])
    print(md_table(cols, data))
