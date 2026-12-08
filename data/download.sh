#!/usr/bin/env bash
# Download one category of the Amazon Reviews'23 dataset (McAuley Lab, UC San Diego)
# straight from the source: one review file and one metadata file.
#
#   ./data/download.sh                  # Pet_Supplies (used by the worked example)
#   ./data/download.sh Home_and_Kitchen # any category name from https://amazon-reviews-2023.github.io/
#
# Files are gzipped JSON Lines and large (several GB for big categories), so they are
# not stored in this repo. Use make_sample.py to cut a small slice once downloaded.
set -euo pipefail

CATEGORY="${1:-Pet_Supplies}"
BASE="https://mcauleylab.ucsd.edu/public_datasets/data/amazon_2023/raw"
DIR="$(cd "$(dirname "$0")" && pwd)/raw"
mkdir -p "$DIR"

for url in "$BASE/review_categories/${CATEGORY}.jsonl.gz" "$BASE/meta_categories/meta_${CATEGORY}.jsonl.gz"; do
  echo "Downloading $url"
  curl -L --fail --continue-at - -o "$DIR/$(basename "$url")" "$url"
done

echo "Saved to $DIR"
