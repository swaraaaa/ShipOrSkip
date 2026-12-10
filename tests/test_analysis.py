"""Sanity checks on the statistical helpers, run in CI on every pull request."""
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
from analyze import main_effect, power_analysis, sample_ratio_mismatch  # noqa: E402


def _groups(c_users, c_conv, t_users, t_conv):
    return pd.DataFrame(
        {
            "experiment_group": ["control", "treatment"],
            "users": [c_users, t_users],
            "conversions": [c_conv, t_conv],
            "conversion_rate": [c_conv / c_users, t_conv / t_users],
        }
    )


def test_identical_groups_show_no_effect():
    r = main_effect(_groups(10_000, 1_200, 10_000, 1_200))
    assert r["abs_diff_pp"] == 0
    assert not r["significant"]


def test_large_real_lift_is_detected():
    r = main_effect(_groups(50_000, 5_000, 50_000, 5_750))  # 10% vs 11.5%
    assert r["significant"]
    assert r["ci95_abs_diff_pp"][0] > 0


def test_srm_flags_a_lopsided_split():
    assert sample_ratio_mismatch(_groups(60_000, 1, 40_000, 1))["srm_detected"]
    assert not sample_ratio_mismatch(_groups(50_010, 1, 49_990, 1))["srm_detected"]


def test_more_users_means_smaller_detectable_effect():
    small = power_analysis(_groups(10_000, 1_200, 10_000, 1_200), 0.12)
    big = power_analysis(_groups(100_000, 12_000, 100_000, 12_000), 0.12)
    assert big["mde_rel_pct"] < small["mde_rel_pct"]
