"""Statistical readout for the landing page A/B test.

Reads the dbt marts from DuckDB and writes:
  outputs/results.json   every number quoted in the README
  outputs/charts/*.png   charts for the readout
"""
from __future__ import annotations

import json
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy import stats
from statsmodels.stats.power import NormalIndPower
from statsmodels.stats.proportion import (
    confint_proportions_2indep,
    proportion_effectsize,
    proportions_ztest,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "outputs"
CHARTS = OUT / "charts"
CHARTS.mkdir(parents=True, exist_ok=True)
ALPHA = 0.05
POWER = 0.80


def data_quality(con) -> dict:
    """How many raw rows were removed and why."""
    q = con.execute(
        """
        select
            (select count(*) from raw.ab_events)                                   as raw_rows,
            (select count(*) from analytics.stg_ab_events where is_misassigned)    as misassigned_rows,
            (select count(*) - count(distinct user_id) from analytics.stg_ab_events
               where not is_misassigned)                                           as duplicate_rows,
            (select count(*) from analytics.fct_experiment_users)                  as clean_users,
            (select min(exposed_date) from analytics.fct_experiment_users)         as start_date,
            (select max(exposed_date) from analytics.fct_experiment_users)         as end_date
        """
    ).fetchdf().iloc[0]
    d = {k: (int(v) if isinstance(v, (int, np.integer)) else str(v)) for k, v in q.items()}
    d["pct_removed"] = round(100 * (d["raw_rows"] - d["clean_users"]) / d["raw_rows"], 2)
    return d


def sample_ratio_mismatch(groups: pd.DataFrame) -> dict:
    """Chi-square check that users split 50/50 as designed."""
    observed = groups["users"].to_numpy()
    expected = np.full(2, observed.sum() / 2)
    chi2, p = stats.chisquare(observed, expected)
    return {"chi2": round(float(chi2), 3), "p_value": round(float(p), 4), "srm_detected": bool(p < 0.001)}


def main_effect(groups: pd.DataFrame) -> dict:
    g = groups.set_index("experiment_group")
    conv = g.loc[["treatment", "control"], "conversions"].to_numpy()
    n = g.loc[["treatment", "control"], "users"].to_numpy()
    p_t, p_c = conv / n

    z, p_two = proportions_ztest(conv, n, alternative="two-sided")
    _, p_one = proportions_ztest(conv, n, alternative="larger")  # H1: new page converts better
    lo, hi = confint_proportions_2indep(conv[0], n[0], conv[1], n[1], method="wald")

    return {
        "control_rate": round(float(p_c), 5),
        "treatment_rate": round(float(p_t), 5),
        "abs_diff_pp": round(float(p_t - p_c) * 100, 3),
        "rel_lift_pct": round(float((p_t - p_c) / p_c) * 100, 2),
        "ci95_abs_diff_pp": [round(lo * 100, 3), round(hi * 100, 3)],
        "z": round(float(z), 3),
        "p_two_sided": round(float(p_two), 4),
        "p_one_sided_new_better": round(float(p_one), 4),
        "significant": bool(p_two < ALPHA),
    }


def power_analysis(groups: pd.DataFrame, baseline: float) -> dict:
    """What lift could this test detect, and how many users would a smaller lift need?"""
    n_per_arm = float(groups["users"].min())
    solver = NormalIndPower()

    # Minimum detectable effect at this sample size
    h = solver.solve_power(nobs1=n_per_arm, alpha=ALPHA, power=POWER, ratio=1.0)
    # invert Cohen's h: h = 2*asin(sqrt(p2)) - 2*asin(sqrt(p1))
    p_mde = np.sin(np.arcsin(np.sqrt(baseline)) + h / 2) ** 2
    mde_rel = (p_mde - baseline) / baseline

    needed = {}
    for rel in (0.01, 0.02, 0.05):
        es = proportion_effectsize(baseline * (1 + rel), baseline)
        needed[f"{int(rel*100)}pct_lift"] = int(np.ceil(solver.solve_power(effect_size=es, alpha=ALPHA, power=POWER)))

    return {
        "users_per_arm": int(n_per_arm),
        "mde_abs_pp": round(float(p_mde - baseline) * 100, 3),
        "mde_rel_pct": round(float(mde_rel) * 100, 2),
        "users_per_arm_needed": needed,
    }


def segment_analysis(df: pd.DataFrame, by_country: pd.DataFrame) -> dict:
    """Does the effect differ by country? Logistic regression with an interaction term."""
    df = df[df["country"] != "Unknown"].copy()
    df["treatment"] = (df["experiment_group"] == "treatment").astype(int)
    full = smf.logit("converted ~ treatment * C(country, Treatment('US'))", data=df).fit(disp=False)
    reduced = smf.logit("converted ~ treatment + C(country, Treatment('US'))", data=df).fit(disp=False)
    lr = 2 * (full.llf - reduced.llf)
    df_diff = full.df_model - reduced.df_model
    p_interaction = stats.chi2.sf(lr, df_diff)

    seg = by_country.pivot(index="country", columns="experiment_group", values=["users", "conversion_rate"])
    rows = {}
    for country in seg.index:
        c, t = seg.loc[country, ("conversion_rate", "control")], seg.loc[country, ("conversion_rate", "treatment")]
        rows[country] = {
            "users": int(seg.loc[country, ("users", "control")] + seg.loc[country, ("users", "treatment")]),
            "control_rate": round(float(c), 5),
            "treatment_rate": round(float(t), 5),
            "rel_lift_pct": round(float((t - c) / c) * 100, 2),
        }
    return {"interaction_lr_p_value": round(float(p_interaction), 4), "by_country": rows}


def novelty_check(daily: pd.DataFrame) -> dict:
    """Is the daily treatment-minus-control gap trending over the test window?"""
    wide = daily.pivot(index="exposed_date", columns="experiment_group", values="conversion_rate").sort_index()
    wide = wide.iloc[1:-1]  # first and last days are partial
    gap = (wide["treatment"] - wide["control"]) * 100
    slope, _, r, p, _ = stats.linregress(np.arange(len(gap)), gap.to_numpy())
    days_new_better = int((gap > 0).sum())
    return {
        "full_days": int(len(gap)),
        "days_treatment_ahead": days_new_better,
        "gap_trend_pp_per_day": round(float(slope), 4),
        "gap_trend_p_value": round(float(p), 4),
    }, wide


def charts(groups: pd.DataFrame, main: dict, wide: pd.DataFrame) -> None:
    plt.rcParams.update({"font.size": 10, "axes.spines.top": False, "axes.spines.right": False})

    # 1. Conversion with 95% CIs
    fig, ax = plt.subplots(figsize=(6, 4))
    g = groups.set_index("experiment_group").loc[["control", "treatment"]]
    p = g["conversion_rate"]
    se = np.sqrt(p * (1 - p) / g["users"])
    ax.bar(["Control (old page)", "Treatment (new page)"], p * 100, yerr=1.96 * se * 100,
           color=["#8a8f98", "#2f6bd6"], capsize=8, width=0.55)
    for i, v in enumerate(p * 100):
        ax.text(i, v + 0.6, f"{v:.2f}%", ha="center")
    ax.set_ylim(0, 14)
    ax.set_ylabel("Conversion rate (%)")
    ax.set_title(f"No significant difference (p = {main['p_two_sided']:.2f})")
    fig.tight_layout()
    fig.savefig(CHARTS / "conversion_by_group.png", dpi=160)
    plt.close(fig)

    # 2. Daily conversion
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(wide.index, wide["control"] * 100, label="Control", color="#8a8f98")
    ax.plot(wide.index, wide["treatment"] * 100, label="Treatment", color="#2f6bd6")
    ax.set_ylabel("Daily conversion rate (%)")
    ax.set_title("Daily conversion: no sustained gap or novelty trend")
    ax.legend(frameon=False)
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(CHARTS / "daily_conversion.png", dpi=160)
    plt.close(fig)


def main() -> None:
    con = duckdb.connect(str(ROOT / "warehouse.duckdb"), read_only=True)
    groups = con.execute("select * from analytics.agg_conversion_by_group order by experiment_group").fetchdf()
    daily = con.execute("select * from analytics.agg_conversion_by_day").fetchdf()
    by_country = con.execute("select * from analytics.agg_conversion_by_country where country <> 'Unknown'").fetchdf()
    users = con.execute("select experiment_group, converted, country from analytics.fct_experiment_users").fetchdf()

    results = {"data_quality": data_quality(con)}
    con.close()

    results["sample_ratio_mismatch"] = sample_ratio_mismatch(groups)
    results["main_effect"] = main_effect(groups)
    results["power"] = power_analysis(groups, results["main_effect"]["control_rate"])
    results["segments"] = segment_analysis(users, by_country)
    results["novelty"], wide = novelty_check(daily)
    charts(groups, results["main_effect"], wide)

    (OUT / "results.json").write_text(json.dumps(results, indent=2))
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
