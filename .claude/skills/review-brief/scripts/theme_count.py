#!/usr/bin/env python3
"""Quantify pain-point themes across the whole category slice, brand vs competitors, with trend and verbatims.

  theme_count.py --category "..." --brand "Blue Buffalo" --themes evidence/x/themes.json --out evidence/x

themes.json: {"Digestive upset": ["diarrh", "vomit"], "Itching": ["itch", "allerg"], ...}
Each list is OR'ed into one case-insensitive regex; word boundaries are added to short tokens.
"""
import argparse, json, os, re
from common import connect, build_slice, rows, md_table, clean

ap = argparse.ArgumentParser()
ap.add_argument("--category", action="append", required=True)
ap.add_argument("--brand", required=True)
ap.add_argument("--themes", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("--since", type=int, default=2016, help="first year of the trend table")
ap.add_argument("--quotes", type=int, default=6)
ap.add_argument("--chars", type=int, default=400)
ap.add_argument("--brand-in-title", action="store_true")
ap.add_argument("--db")
a = ap.parse_args()

themes = json.load(open(a.themes))
def to_regex(terms):
    parts = []
    for t in terms:
        t = t.strip()
        if re.fullmatch(r"[a-z0-9' -]+", t, re.I): parts.append(rf"\b{re.escape(t)}\w*")
        else: parts.append(t)
    return "(?i)(" + "|".join(parts) + ")"
regexes = {k: to_regex(v) for k, v in themes.items()}

con = connect(a.db)
total, brand_n = build_slice(con, a.category, a.brand, include_title=a.brand_in_title)
con.execute("CREATE OR REPLACE TEMP TABLE flagged AS SELECT *, lower(coalesce(review_title,'') || ' ' || coalesce(text,'')) AS body, "
            + ", ".join(f"regexp_matches(body, ?) AS t{i}" for i in range(len(regexes))) + " FROM (SELECT *, lower(coalesce(review_title,'') || ' ' || coalesce(text,'')) AS body FROM slice)",
            list(regexes.values()))

md = [f"# Theme quantification — {' / '.join(a.category)} — brand: {a.brand}\n",
      f"{total:,} category reviews, {brand_n:,} brand reviews. 'neg' = 1–3★. Rates are % of reviews in that group mentioning the theme.\n"]
summary = []
for i, name in enumerate(regexes):
    (r,) = rows(con, f"""
      SELECT
        sum((t{i} AND is_brand AND rating<=3)::INT)                                    AS brand_neg_mentions,
        round(100.0*sum((t{i} AND is_brand AND rating<=3)::INT)/nullif(sum((is_brand AND rating<=3)::INT),0),1)   AS brand_neg_rate,
        round(100.0*sum((t{i} AND NOT is_brand AND rating<=3)::INT)/nullif(sum((NOT is_brand AND rating<=3)::INT),0),1) AS comp_neg_rate,
        round(100.0*sum((t{i} AND is_brand)::INT)/nullif(sum(is_brand::INT),0),1)      AS brand_all_rate,
        round(100.0*sum((t{i} AND NOT is_brand)::INT)/nullif(sum((NOT is_brand)::INT),0),1) AS comp_all_rate,
        round(avg(CASE WHEN t{i} AND is_brand THEN rating END),2)                       AS brand_avg_rating_when_mentioned,
        round(avg(CASE WHEN t{i} AND NOT is_brand THEN rating END),2)                   AS comp_avg_rating_when_mentioned,
        round(100.0*sum((t{i} AND is_brand AND rating<=3 AND review_year>=2021)::INT)/nullif(sum((is_brand AND rating<=3 AND review_year>=2021)::INT),0),1) AS brand_neg_rate_2021plus
      FROM flagged""")[1]
    summary.append((name,) + tuple(r))
cols = ["theme", "brand_neg_mentions", "brand_neg_rate", "comp_neg_rate", "brand_all_rate", "comp_all_rate",
        "brand_avg★_when_mentioned", "comp_avg★_when_mentioned", "brand_neg_rate_2021+"]
summary.sort(key=lambda x: -(x[2] or 0))
md.append("## Summary (sorted by brand negative-mention rate)\n\n" + md_table(cols, summary) + "\n")
md.append("Read: high brand_neg_rate = the brand's unhappy buyers complain about this; brand_neg_rate > comp_neg_rate = the brand is worse than the field here; "
          "low brand_avg★_when_mentioned = mentioning it drags satisfaction; rising 2021+ rate = growing.\n")

n = len(regexes)
rate_cols = ", ".join(f"round(100.0*sum((t{i} AND rating<=3)::INT)/nullif(sum((rating<=3)::INT),0),1)" for i in range(n))
theme_names = list(regexes)

cols_p, data_p = rows(con, f"""
  SELECT left(product_title, 70) AS product, count(*) AS reviews, round(avg(rating),2) AS avg_rating,
         sum((rating<=3)::INT) AS neg_n, {rate_cols}
  FROM flagged WHERE is_brand GROUP BY product_title ORDER BY reviews DESC LIMIT 12""")
md.append("## Where it hits — brand products (% of each product's 1–3★ reviews mentioning the theme)\n\n"
          + md_table(cols_p[:4] + theme_names, data_p) + "\n")

cols_b, data_b = rows(con, f"""
  SELECT CASE WHEN is_brand THEN '* ' || brand ELSE brand END AS brand, count(*) AS reviews, round(avg(rating),2) AS avg_rating,
         sum((rating<=3)::INT) AS neg_n, {rate_cols}
  FROM flagged GROUP BY brand, is_brand HAVING count(*) >= 1000 ORDER BY reviews DESC LIMIT 14""")
md.append("## Competitor benchmark — brands with 1000+ reviews (% of each brand's 1–3★ reviews mentioning the theme; lower = better)\n\n"
          + md_table(cols_b[:4] + theme_names, data_b) + "\n")

GENERIC = {"the", "brand", "company", "co", "inc", "llc", "official", "store", "products"}
def name_patterns(name):
    full = re.sub(r"\s+", " ", name.lower().replace("’", "'")).strip()
    pats = {full}
    if "&" in full: pats.add(full.replace("&", "and"))
    words = [w for w in full.replace("&", "and").split() if w not in GENERIC]
    if len(words) >= 3: pats.add(" ".join(words[-2:]))
    short = " ".join(words)
    if short != full and len(short) >= 5: pats.add(short)
    for p in list(pats):  # singular and non-possessive forms: "scotch-brites" -> "scotch-brite", "elsey's" -> "elsey"
        if p.endswith("'s"): pats.add(p[:-2])
        elif p.endswith("s") and len(p) > 5: pats.add(p[:-1])
    pats = {p for p in pats if not any(o != p and o in p for o in pats)}  # keep only the shortest forms
    return sorted(p for p in pats if len(p) >= 4)
_, comp_brands = rows(con, "SELECT brand FROM flagged WHERE NOT is_brand AND brand IS NOT NULL GROUP BY 1 ORDER BY count(*) DESC LIMIT 20")
sw = []
for (b,) in comp_brands:
    pats = name_patterns(b)
    if not pats:  # very short brand names (e.g. 'WAG') are too ambiguous to search for
        continue
    cond = " OR ".join("body LIKE ?" for _ in pats)
    (cnt,) = rows(con, f"SELECT count(*) FROM flagged WHERE is_brand AND rating<=3 AND review_year>=2019 AND ({cond})", [f"%{p}%" for p in pats])[1][0]
    if cnt: sw.append((b, cnt, " | ".join(pats)))
sw.sort(key=lambda x: -x[1])
md.append("## Competitors named in the brand's 1–3★ reviews since 2019 (who buyers say they are switching to)\n\n"
          + md_table(["competitor", "mentions", "matched on"], sw)
          + "\n\nCheck for collisions with the brand's own product or scent names before quoting these (e.g. a scent or product name that is also a competitor's brand name).\n")

# trend: share of negative reviews mentioning each theme, by year, brand vs competitors
for i, name in enumerate(regexes):
    cols_t, data_t = rows(con, f"""
      SELECT review_year,
        round(100.0*sum((t{i} AND is_brand AND rating<=3)::INT)/nullif(sum((is_brand AND rating<=3)::INT),0),1) AS brand_neg_rate,
        sum((is_brand AND rating<=3)::INT) AS brand_neg_n,
        round(100.0*sum((t{i} AND NOT is_brand AND rating<=3)::INT)/nullif(sum((NOT is_brand AND rating<=3)::INT),0),1) AS comp_neg_rate,
        sum((NOT is_brand AND rating<=3)::INT) AS comp_neg_n
      FROM flagged WHERE review_year >= ? GROUP BY 1 ORDER BY 1""", [a.since])
    md.append(f"### Trend — {name}\n\n{md_table(cols_t, data_t)}\n")

# verbatims: brand negative (most helpful, recent-first tie-break) + competitor positive on the same theme
for i, name in enumerate(regexes):
    md.append(f"## Verbatims — {name}\n")
    for label, where in [("Brand, negative", f"t{i} AND is_brand AND rating<=3"),
                         ("Competitors, negative", f"t{i} AND NOT is_brand AND rating<=3"),
                         ("Competitors, positive (what they get right)", f"t{i} AND NOT is_brand AND rating=5")]:
        _, data_v = rows(con, f"""SELECT rating, review_year, helpful_vote, brand, product_title, review_title, text
                                  FROM flagged WHERE {where} AND length(text)>40 AND review_year>=2018
                                  ORDER BY helpful_vote DESC, review_date DESC LIMIT ?""", [a.quotes])
        md.append(f"**{label}**")
        for rating, yr, hv, brand, pt, rt, tx in data_v:
            md.append(f"- [{rating}★ {yr} hv{hv}] {clean(brand,30)} — {clean(pt,60)}: **{clean(rt,100)}** {clean(tx, a.chars)}")
        md.append("")

os.makedirs(a.out, exist_ok=True)
path = os.path.join(a.out, "themes.md")
with open(path, "w") as f: f.write("\n".join(md))
json.dump([dict(zip(cols, s)) for s in summary], open(os.path.join(a.out, "themes_summary.json"), "w"), indent=1, default=str)
print(f"wrote {path}")
