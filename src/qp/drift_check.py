from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from src.config import PSI_ALERT, PSI_WARN

TRAINING_SET = Path("data/processed/training_set.csv")
SCORING_SET = Path("data/processed/scoring_set.csv")
REPORT = Path("reports/drift_report.json")

NOT_FEATURES = {"pseudo_id", "churned", "is_churned"}
WARN, ALERT = PSI_WARN, PSI_ALERT
N_BINS = 10
EPS = 1e-4
ACTIONS = {
    "OK": "none",
    "WARN": "monitor; inform the Owner",
    "ALERT": "revalidate: retrain, re-run fairness + drift, re-sign approvals",
}

def psi(expected: np.ndarray, actual: np.ndarray) -> float:
    e = np.clip(expected, EPS, None)
    a = np.clip(actual, EPS, None)
    return float(np.sum((a - e) * np.log(a / e)))


def numeric_psi(train: pd.Series, today: pd.Series) -> float:
    edges = np.unique(np.quantile(train.dropna(), np.linspace(0, 1, N_BINS + 1)))
    edges[0], edges[-1] = -np.inf, np.inf
    e = pd.cut(train, edges).value_counts(normalize=True, sort=False).to_numpy()
    a = pd.cut(today, edges).value_counts(normalize=True, sort=False).to_numpy()
    return psi(e, a)


def categorical_psi(train: pd.Series, today: pd.Series) -> float:
    cats = sorted(set(train.dropna().astype(str)) | set(today.dropna().astype(str)))
    e = train.astype(str).value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy()
    a = today.astype(str).value_counts(normalize=True).reindex(cats, fill_value=0).to_numpy()
    return psi(e, a)


def status_of(value: float) -> str:
    return "ALERT" if value >= ALERT else "WARN" if value >= WARN else "OK"


def compare(train: pd.DataFrame, today: pd.DataFrame) -> dict:
    features = [c for c in train.columns if c not in NOT_FEATURES]
    missing = [c for c in features if c not in today.columns]
    if missing:
        raise ValueError(f"scoring set is missing features {missing}: schemas differ")

    out = {}
    for col in features:
        is_numeric = pd.api.types.is_numeric_dtype(train[col]) and train[col].nunique() > 2
        value = numeric_psi(train[col], today[col]) if is_numeric else categorical_psi(train[col], today[col])
        status = status_of(value)
        out[col] = {
            "type": "numeric" if is_numeric else "categorical",
            "psi": round(value, 4), "status": status, "action": ACTIONS[status],
        }
        if is_numeric:
            out[col]["mean_train"] = round(float(train[col].mean()), 2)
            out[col]["mean_today"] = round(float(today[col].mean()), 2)
    return out


def main() -> int:
    p = argparse.ArgumentParser(description="Check for drift between training and scoring datasets")
    p.add_argument("--training-set", type=Path, default=TRAINING_SET)
    p.add_argument("--scoring-set", type=Path, default=SCORING_SET)
    p.add_argument("--report", type=Path, default=REPORT)
    args = p.parse_args()

    train = pd.read_csv(args.training_set)
    today = pd.read_csv(args.scoring_set)
    features = compare(train, today)

    order = ["OK", "WARN", "ALERT"]
    overall = max((f["status"] for f in features.values()), key=order.index)
    report = {"metric": "PSI", "thresholds": {"warn": WARN, "alert": ALERT},
              "n_train": len(train), "n_today": len(today),
              "features": features, "overall": overall, "action": ACTIONS[overall]}

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    for name, f in features.items():
        print(f"  {name:<20} PSI={f['psi']:<7} {f['status']}")
    print(f"Drift overall: {overall} ({ACTIONS[overall]}) -> {args.report}")
    # D6: PSI >= ALERT blocks; WARN is reported but does not block.
    return 1 if overall == "ALERT" else 0


if __name__ == "__main__":
    sys.exit(main())
