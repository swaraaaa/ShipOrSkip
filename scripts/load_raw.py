"""Load the raw CSVs into a local DuckDB warehouse (schema: raw).

For BigQuery, use scripts/load_bigquery.sh instead; the dbt models are the same.
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "warehouse.duckdb"
RAW = ROOT / "data" / "raw"

con = duckdb.connect(str(DB))
con.execute("create schema if not exists raw")
con.execute(
    f"""
    create or replace table raw.ab_events as
    select * from read_csv('{RAW / "ab_data.csv"}', header = true,
        columns = {{'user_id': 'BIGINT', 'timestamp': 'VARCHAR', 'group': 'VARCHAR',
                   'landing_page': 'VARCHAR', 'converted': 'INTEGER'}})
    """
)
con.execute(
    f"""
    create or replace table raw.countries as
    select * from read_csv('{RAW / "countries.csv"}', header = true,
        columns = {{'user_id': 'BIGINT', 'country': 'VARCHAR'}})
    """
)
for t in ("raw.ab_events", "raw.countries"):
    n = con.execute(f"select count(*) from {t}").fetchone()[0]
    print(f"loaded {t}: {n:,} rows")
con.close()
