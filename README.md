# ShipOrSkip: Landing Page A/B Test Analysis

A complete A/B test readout, start to finish: raw event logs → SQL transformations in **dbt** → statistical analysis in **Python** → a recommendation on whether to ship and a plan for the next test.

The dbt models run on **DuckDB** locally and on **BigQuery** with a one line target switch.

## The business question

A company tested a redesigned landing page (treatment) against the current page (control) to see whether it lifts conversion. The product team wants to know: **ship it, kill it, or keep testing?**

## Recommendation

**Don't ship the new page.** It converted at 11.88% vs. 12.04% for the current page (−1.3% relative). The difference is not statistically significant (p = 0.19), and the 95% confidence interval for the change runs from −0.39 to +0.08 percentage points, so the best case is a negligible gain while a small loss is equally consistent with the data. There is essentially no evidence the new page is better (one sided p = 0.91).

**Next test:** this test had 80% power to detect a relative lift of about 2.8%. Lifts smaller than that need far more traffic (about 1.15M users per arm for a 1% lift), so the next variant should be a bolder change aimed at a 5%+ lift, which needs only about 47K users per arm, roughly a week of this traffic.

## Results

| Metric | Value |
|---|---|
| Raw events | 294,478 |
| Rows removed (group/page mismatch, duplicate users) | 3,894 (1.32%) |
| Users analyzed | 290,584 over 23 days |
| Control conversion | 12.04% |
| Treatment conversion | 11.88% |
| Absolute difference (95% CI) | −0.16 pp (−0.39 to +0.08) |
| Two sided p value | 0.19 |
| Minimum detectable effect (80% power, α = 0.05) | 2.8% relative |

### Checks that make the result trustworthy

* **Sample ratio mismatch:** groups split 145,274 vs. 145,310 (χ² p = 0.95), so randomization worked.
* **Data quality:** 3,893 rows showed users a page that didn't match their assigned group; they were dropped because we can't tell which experience they saw. One duplicate user was deduplicated to their first exposure. dbt tests enforce one row per user and a valid group/page pairing.
* **Segments:** the effect does not differ significantly by country (logistic regression interaction test, p = 0.29). US −1.8%, UK +1.0%, Canada −5.8% relative, none individually meaningful.
* **Novelty effect:** across 21 full days the treatment led on only 6, and the daily gap shows no trend (p = 0.53), so waiting longer is unlikely to change the answer.

![Conversion by group](outputs/charts/conversion_by_group.png)
![Daily conversion](outputs/charts/daily_conversion.png)

## How it's built

```
data/raw/                 raw CSV exports
scripts/load_raw.py       load raw data into DuckDB
scripts/load_bigquery.sh  load raw data into BigQuery (sandbox works)
dbt/models/
  staging/                type casting, flag group/page mismatches
  intermediate/           drop mismatches, dedupe to first exposure per user
  marts/                  fct_experiment_users + conversion by group, day, country
dbt/tests/                custom data test: served page must match group
analysis/analyze.py       SRM check, z test, CI, power analysis, segments, novelty
tests/                    unit tests for the stats functions
.github/workflows/ci.yml  runs dbt build, pytest and the analysis on every pull request and daily on a schedule
```

## Run it

```bash
pip install -r requirements.txt
python scripts/load_raw.py
cd dbt && dbt build --profiles-dir . && cd ..
pytest -q
python analysis/analyze.py      # writes outputs/results.json and charts
```

**On BigQuery:**

```bash
pip install dbt-bigquery
gcloud auth application-default login
PROJECT=your-project ./scripts/load_bigquery.sh
cd dbt && GCP_PROJECT=your-project dbt build --profiles-dir . --target bigquery
```

## Data

Public landing page experiment dataset from the Udacity Data Analyst program (`ab_data.csv`, `countries.csv`), as published in [Hindhuja-Gutha/Analyze-AB-TestResults](https://github.com/Hindhuja-Gutha/Analyze-AB-TestResults). Company and product are anonymized in the source.
