import os, re, sys
import duckdb

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROJECT_DIR = os.path.abspath(os.path.join(SKILL_DIR, "..", "..", ".."))
DEFAULT_DB = os.path.join(PROJECT_DIR, "reviews.duckdb")


def connect(db=None):
    db = db or os.environ.get("REVIEW_DB") or DEFAULT_DB
    if not os.path.exists(db):
        sys.exit(f"Database not found: {db}\nBuild it first: python3 scripts/build_index.py --reviews <Category>.jsonl.gz --meta meta_<Category>.jsonl.gz --db {db}")
    con = duckdb.connect(db, read_only=True)
    con.execute("SET memory_limit='6GB'")
    return con


def category_predicate(categories):
    """Each item matches category_path as a case-insensitive substring; prefix with '=' for exact match."""
    parts, params = [], []
    for c in categories:
        c = c.strip()
        if c.startswith("="):
            parts.append("category_path = ?"); params.append(c[1:].strip())
        else:
            parts.append("category_path ILIKE ?"); params.append(f"%{c}%")
    return "(" + " OR ".join(parts) + ")", params


def brand_predicate(brand, include_title=False):
    b = f"%{brand.strip()}%"
    sql = "(brand ILIKE ? OR store ILIKE ?)"
    params = [b, b]
    if include_title:
        sql = "(brand ILIKE ? OR store ILIKE ? OR title ILIKE ?)"
        params.append(b)
    return sql, params


def build_slice(con, categories, brand, since=None, include_title=False):
    """Create TEMP table `slice`: every review in the category, flagged is_brand."""
    cat_sql, cat_params = category_predicate(categories)
    br_sql, br_params = brand_predicate(brand, include_title)
    since_sql = "AND r.review_year >= ?" if since else ""
    # brand predicate is in the SELECT list, so its params bind first
    params = br_params + cat_params + ([since] if since else [])
    con.execute(f"""
    CREATE OR REPLACE TEMP TABLE slice AS
    SELECT r.rating, r.title AS review_title, r.text, r.parent_asin, r.review_date, r.review_year,
           r.helpful_vote, r.verified_purchase,
           p.title AS product_title, p.brand, p.category_path, p.price, p.average_rating, p.rating_number,
           {br_sql} AS is_brand
    FROM reviews r
    JOIN products p USING (parent_asin)
    WHERE {cat_sql} {since_sql}
    """, params)
    return con.execute("SELECT count(*), sum(is_brand::INT) FROM slice").fetchone()


def rows(con, sql, params=None):
    cur = con.execute(sql, params or [])
    cols = [d[0] for d in cur.description]
    return cols, cur.fetchall()


def md_table(cols, data, floatfmt="{:.2f}"):
    def fmt(v):
        if v is None: return ""
        if isinstance(v, float): return floatfmt.format(v)
        return str(v).replace("|", "\\|").replace("\n", " ")
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in data:
        out.append("| " + " | ".join(fmt(v) for v in r) + " |")
    return "\n".join(out)


def clean(text, limit):
    if not text: return ""
    t = re.sub(r"\s+", " ", text).strip()
    return t if len(t) <= limit else t[:limit].rsplit(" ", 1)[0] + " …"


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
