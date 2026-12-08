---
name: review-brief
description: Mine Amazon product reviews into a near-term innovation brief for one product category and one brand. Finds the top consumer pain point the brand has not solved, checks it against competitors across every review in the category, and writes a Markdown brief around it with evidence. Use this whenever the user names a category and a brand and wants an innovation brief, a consumer tension, a near-term innovation idea, a white space or unmet need analysis, or asks what reviews say about a brand versus its competitors, even if they never say "brief". Also use it to explore the review database (which categories, brands and complaint themes exist).
---

# Reviews to innovation brief

Turn Amazon review data into an innovation brief for one category and one brand. The brief is built around a single **consumer tension**: the most important thing shoppers in the category still complain about that the brand has not solved, and that the brand could fix with near-term innovation. Everything else in the brief is the case for solving that tension, backed by numbers from the reviews.

## Inputs

The user gives three things: **category** (for example "dog food"), **brand** (for example "Blue Buffalo") and the **horizon** (usually "near-term innovation"). If one is missing, ask once.

Near-term means something that could ship in roughly 12 to 18 months on existing technology: a new variant or SKU, a format or size, a formula adjustment, packaging, a claim. Not new-to-world technology and not a new category entry.

## Setup (once per machine)

- `python3` with `duckdb`: `python3 -m pip install --user duckdb`
- `reviews.duckdb` in the project root. Build it from a review file and its metadata file:
  `python3 $S/build_index.py --reviews <reviews>.jsonl.gz --meta <meta>.jsonl.gz --db reviews.duckdb`
  Use the sample in `data/sample/` to try things in seconds, or run `data/download.sh <Category>` for a full Amazon category from https://amazon-reviews-2023.github.io/. To cover another category, build a second database (`--db reviews_<name>.duckdb`) and pass `--db` (or set `REVIEW_DB`) to every script.

All scripts live in `scripts/`. Run them from the project root with `S=.claude/skills/review-brief/scripts`.

## Workflow

### 1. Resolve the category and brand

```bash
python3 $S/explore.py categories --match "dogs > food"
python3 $S/explore.py brands --category "=<exact category path>"
```

Pick the leaf path(s) that mean what the user means. Prefix a path with `=` for an exact match; a bare string matches as a substring, which can pull in neighboring products (a search for "food" can also catch food bowls). Several `--category` flags are allowed when the user's category spans leaves.

Brand names in the data are messy (the same brand can appear under its own name and its store name). Check the brand's review count is plausible and that the substring catches all its spellings without catching another brand. `explore.py products --category ... --brand ...` shows the lineup that matched.

### 2. Build the evidence pack

```bash
python3 $S/mine.py --category "=..." --brand "<Brand>" --out evidence/<category>-<brand>
```

Read `evidence/.../pack.md` in full. It is long (read it in chunks) but it is the raw material: category trend by year, brand versus competitor table, the brand's own lineup (so you know what it already sells), top competitor products, and about 340 sampled reviews in four blocks: brand negatives, competitor negatives, brand positives, competitor positives. Half of each block is the most helpful reviews and half is random, all from 2019 on.

### 3. Identify candidate pain points

While reading, keep a running list of candidate tensions. A tension is a want plus the obstacle, in the shopper's own words. Group complaints into 6 to 10 themes and for each note:

- what exactly goes wrong, and on which products (the brand's, competitors' or both);
- whether the brand's lineup already answers it. Check lineup titles and features: if people complain about a missing size and the brand already sells it, the real question is whether that product is itself complained about;
- whether a competitor is praised for solving it (their 5 star reviews). That is both the switching risk and the future source of volume;
- whether it is a product issue at all. Shipping damage, Amazon packaging, counterfeit or third party sellers, and price-only complaints are noise for a brief. Mention them to the user, don't build on them.

Write the themes to `evidence/.../themes.json`:

```json
{"Digestive upset": ["diarrh", "vomit", "loose stool"], "Won't eat it": ["won't eat", "refuse", "picky"], "Itching": ["itch", "scratch", "allerg"]}
```

Plain words are treated as stems (`itch` matches itchy and itching); regex is allowed for anything fancier.

### 4. Quantify across the whole category

```bash
python3 $S/theme_count.py --category "=..." --brand "<Brand>" --themes evidence/.../themes.json --out evidence/...
```

Read `themes.md`. The summary table ranks themes by the share of the brand's 1 to 3 star reviews that mention them, next to the competitors' rate, the rating when mentioned and the 2021+ rate. Below it are per-product hit rates, a competitor benchmark, the competitors named in the brand's negative reviews, per-year trends and verbatims. Check the verbatims to make sure keywords aren't catching unrelated text; refine `themes.json` and rerun. One or two passes is normal.

### 5. Recommend three tensions and let the user choose

Score each theme on:

- **Prevalence:** brand_neg_rate and raw mention count. A tension needs to be common, not just vivid.
- **Unsolved for the brand:** brand_neg_rate at or above competitors', or a low brand rating when mentioned, and nothing in the lineup that addresses it.
- **Momentum:** 2021+ rate rising versus earlier years.
- **Competitive threat:** competitors praised for exactly this; switching is happening.
- **Near-term feasibility:** fixable with a variant, formula, format, size, packaging or claim.

Then **stop and present the top three** as numbered recommendations. This checkpoint is part of the workflow, not optional. For each one give: the tension as one first-person sentence in quotation marks ("I want X, but Y", wording lifted from real verbatims); two or three lines of evidence (key rates versus competitors, the trend, which products it hits, which competitor is winning on it); and the near-term solution it implies (product and format). Order them by your recommendation and say in one line why #1 is first. Ask the user to choose and wait. Do not write the brief on your own pick. If the user adjusts a tension or combines two, use their version.

### 6. Write the brief for the chosen tension

Read `references/brief_template.md` (what each section has to argue) and write `evidence/.../brief.md` following it.

- Every section carries a number from the evidence: mention rates, rating gaps, trend, review volumes, brand share of reviews. Say what the number is ("34% of the brand's 1 to 3 star puppy food reviews mention digestive upset, versus 19% for other puppy foods"). These are review metrics, not sales.
- Never invent sales, share or dollar figures. Where the template asks for them, write "TBD, needs sales data" or state an explicit, labelled assumption.
- Name the competitor products reviews show people switching to and the attributes they are praised for. Those are the feasibility benchmarks and the source of volume.
- The solution is a concrete near-term offering: product, format, size and channel.
- Give the project a short one-word code name, or use the user's naming convention if they have one.

### 7. Check and deliver

Reread the brief against the evidence files: every number should trace to `pack.md` or `themes.md`, every quote to a real review. Deliver the brief plus a short summary: the tension chosen, its key numbers, and the open questions the user still has to answer.

## Notes

- Amazon Reviews'23 runs through 2023; say so if the user asks about the latest trends.
- A brand with fewer than about 500 reviews in the category gives thin evidence. Say so and lean on category-wide themes.
- `pack.json` and `themes_summary.json` hold the same data as the Markdown for anything programmatic.
