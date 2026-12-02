"""Fairness (D5) and drift (D6) checks, tested both ways on synthetic data.

These tests prove the checks pass on healthy data and fail on biased or
drifted data, so a PASS or FAIL in the real reports means something.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from src.config import PSI_ALERT
from src.qp.drift_check import compare
from src.qp.fairness_check import evaluate


def group(name, n, positives, tp, fp):
    """n people, `positives` true churners, tp of them flagged, fp non-churners flagged."""
    y_true = [1] * positives + [0] * (n - positives)
    y_pred = [1] * tp + [0] * (positives - tp) + [1] * fp + [0] * (n - positives - fp)
    return pd.DataFrame({"y_true": y_true, "y_pred": y_pred, "age_band": name})


# --- Fairness (D5) --------------------------------------------------------------

def test_fairness_passes_when_groups_are_treated_alike():
    df = pd.concat([group("18-29", 100, 20, 12, 16), group("60+", 100, 20, 12, 16)])
    result = evaluate(df, "age_band")
    assert result["parity"]["status"] == "PASS"
    assert result["equalized_odds"]["status"] == "PASS"
    assert result["status"] == "PASS"


def test_fairness_fails_when_one_group_is_targeted_much_less():
    df = pd.concat([group("18-29", 100, 20, 16, 24), group("60+", 100, 20, 4, 4)])
    result = evaluate(df, "age_band")
    assert result["parity"]["status"] == "FAIL"
    assert result["equalized_odds"]["status"] == "FAIL"
    assert result["status"] == "FAIL"


def test_fairness_marks_small_groups_insufficient_instead_of_judging_them():
    df = pd.concat([
        group("18-29", 100, 20, 12, 16), group("60+", 100, 20, 12, 16),
        group("unknown", 40, 5, 5, 35),   # excluded by design
        group("45-59", 20, 3, 0, 0),      # fewer than 30 people
    ])
    result = evaluate(df, "age_band")
    assert result["groups"]["45-59"]["status"] == "insufficient"
    assert result["groups"]["unknown"]["status"] == "insufficient"
    assert result["status"] == "PASS"


# --- Drift (D6) -------------------------------------------------------------------

def frame(rng, n, recency_mean, tiers):
    return pd.DataFrame({
        "pseudo_id": [f"{i:016x}" for i in range(n)],
        "recency_days": rng.normal(recency_mean, 30, n).round(),
        "loyalty_tier": rng.choice(tiers, n),
        "is_churned": rng.integers(0, 2, n),
    })


def test_drift_ok_on_same_distribution():
    rng = np.random.default_rng(0)
    out = compare(frame(rng, 2000, 100, ["gold", "silver"]), frame(rng, 2000, 100, ["gold", "silver"]))
    assert {f["status"] for f in out.values()} == {"OK"}
    assert "is_churned" not in out and "pseudo_id" not in out


def test_drift_alert_on_shifted_numeric_and_new_category():
    rng = np.random.default_rng(0)
    out = compare(frame(rng, 2000, 100, ["gold", "silver"]), frame(rng, 2000, 250, ["platinum"]))
    assert out["recency_days"]["status"] == "ALERT" and out["recency_days"]["psi"] >= PSI_ALERT
    assert out["loyalty_tier"]["status"] == "ALERT"
