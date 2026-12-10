#!/usr/bin/env bash
# Load the raw CSVs into BigQuery (works in the free BigQuery sandbox).
# Usage: PROJECT=my-gcp-project ./scripts/load_bigquery.sh
set -euo pipefail
: "${PROJECT:?set PROJECT to your GCP project id}"

bq --project_id="$PROJECT" mk -f --dataset raw

bq --project_id="$PROJECT" load --replace --skip_leading_rows=1 --source_format=CSV \
  raw.ab_events data/raw/ab_data.csv \
  user_id:INT64,timestamp:STRING,group:STRING,landing_page:STRING,converted:INT64

bq --project_id="$PROJECT" load --replace --skip_leading_rows=1 --source_format=CSV \
  raw.countries data/raw/countries.csv \
  user_id:INT64,country:STRING

echo "Loaded. Now run: dbt build --target bigquery"
