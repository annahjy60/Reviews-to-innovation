# Reviews to innovation

A Claude Code skill that turns Amazon product reviews into a near-term innovation brief.

Give it a product category and a brand. It finds the consumer pain point that shoppers keep raising and the brand has not solved, checks how the brand compares with every competitor in the category, and writes a one-page brief built around that tension, with the numbers and verbatims to back it up.

I built it with Claude Code to speed up the front end of innovation work: getting from "what are people complaining about?" to an evidence-backed brief takes minutes instead of weeks of reading reviews by hand.

**Worked example:** [Blue Buffalo puppy food](examples/blue-buffalo/brief.md), built from the sample data in this repo. It found that digestive upset shows up in 33.8% of Blue Buffalo's negative puppy food reviews, against 18.9% for other puppy foods, and turned that into a near-term product idea.

## How it works

1. **Resolve** the category and brand in the data (brand names in Amazon metadata are messy).
2. **Mine** an evidence pack: category trend by year, brand versus competitors, the brand's own lineup, top competitor products, and about 340 sampled positive and negative reviews.
3. **Theme** the complaints into 6 to 10 pain points, in the shoppers' own words.
4. **Quantify** each theme across every review in the category: how often the brand's unhappy buyers mention it versus competitors' buyers, the rating when it comes up, the trend since 2021, and which competitors those buyers say they are switching to.
5. **Recommend** the top three consumer tensions and wait for you to pick one.
6. **Write** the brief: consumer tension, evidence, competitive landscape, proposed near-term product, desirability, feasibility and viability, source of volume, risks, open questions.

Claude does the reading and judgment; the Python scripts do the counting with DuckDB, so every number in the brief traces back to a query.

## Data

The skill uses [Amazon Reviews'23](https://amazon-reviews-2023.github.io/) from the McAuley Lab at UC San Diego: 571 million reviews across 33 categories, 1996 to 2023, as gzipped JSON Lines files.

The full files are too large for GitHub (several GB per category), so this repo includes:

- `data/download.sh`, which downloads the original review and metadata files for any category straight from the source:
  ```bash
  ./data/download.sh Pet_Supplies
  ```
- `data/sample/`, a 16 MB slice of the original files (67,048 dog food reviews from 2022 to 2023, same JSON format, split into parts under 4 MB) so you can run everything right away.
- `scripts/make_sample.py`, which cuts your own slice from a full download.

If you use the data, please cite: Hou, Y., Li, J., He, Z., Yan, A., Chen, X., and McAuley, J. (2024). *Bridging Language and Items for Retrieval and Recommendation.* arXiv:2403.03952.

## Quick start

```bash
git clone https://github.com/annahjy60/reviews-to-innovation
cd reviews-to-innovation
python3 -m pip install --user duckdb

S=.claude/skills/review-brief/scripts
python3 $S/build_index.py --reviews "data/sample/dog_food_reviews_part*.jsonl.gz" \
    --meta "data/sample/dog_food_meta_part*.jsonl.gz" --db reviews.duckdb
```

Then open the folder in Claude Code and ask something like:

> Write a near-term innovation brief for Blue Buffalo in dog food.

Claude picks up the skill from `.claude/skills/review-brief/` and runs the workflow, stopping to let you choose the tension before it writes the brief.

You can also run the scripts yourself:

```bash
python3 $S/explore.py categories --match "dogs > food"
python3 $S/explore.py brands --category "Dogs > Food"
python3 $S/mine.py --category "Dogs > Food" --brand "Blue Buffalo" --since 2022 --out evidence/dog-food-blue-buffalo
python3 $S/theme_count.py --category "Dogs > Food" --brand "Blue Buffalo" --since 2022 \
    --themes examples/blue-buffalo/themes.json --out evidence/dog-food-blue-buffalo
```

## Repo layout

```
.claude/skills/review-brief/
  SKILL.md                      the workflow Claude follows
  references/brief_template.md  what each section of the brief has to argue
  scripts/
    build_index.py              load review and metadata files into DuckDB
    make_sample.py              cut a category slice from the full files
    explore.py                  find category paths, brands and product lineups
    mine.py                     build the evidence pack for one brand
    theme_count.py              quantify pain point themes, brand versus competitors
    common.py                   shared helpers
data/
  download.sh                   fetch a full category from the source
  sample/                       dog food slice (2022 to 2023) in the original format
examples/blue-buffalo/          the worked example: brief plus the evidence behind it
```

## Limits

- Review metrics are not sales. The brief never invents revenue, share or dollar figures; it marks them as open questions.
- Amazon Reviews'23 ends in 2023.
- Keyword theming can catch unrelated text, so the workflow checks verbatims and refines themes before trusting a number.

## License

Code is MIT licensed. The review data belongs to its original authors and is subject to the dataset's own terms.
