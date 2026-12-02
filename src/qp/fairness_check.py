from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
from fairlearn.metrics import (
    MetricFrame, count, false_positive_rate, selection_rate, true_positive_rate,
)

from src.config import (
    DEMOGRAPHIC_PARITY_MAX_GAP, EQUALIZED_ODDS_MAX_GAP, FAIRNESS_MIN_GROUP_SIZE, FAIRNESS_MIN_POSITIVES,
)

PREDICTIONS = Path("reports/predictions.csv")
AUDIT = Path("data/restricted/fairness_audit.csv")
REPORT = Path("reports/fairness_report.json")

ATTRIBUTES = ["age_band", "country"]
EO_THRESHOLD = EQUALIZED_ODDS_MAX_GAP
PARITY_THRESHOLD = DEMOGRAPHIC_PARITY_MAX_GAP
MIN_GROUP = FAIRNESS_MIN_GROUP_SIZE
MIN_POSITIVES = FAIRNESS_MIN_POSITIVES
NOT_EVALUATED = {"unknown", "all"}

Y_TRUE = ["y_true", "is_churned", "churned"]
Y_PRED = ["y_pred", "predicted_churn"]


def pick(df: pd.DataFrame, candidates: list[str]) -> str:
    for c in candidates:
        if c in df.columns:
            return c
    raise ValueError(f"predictions file needs one of {candidates}, got {list(df.columns)}")


def gap(table: pd.DataFrame, groups: list, col: str) -> float:
    sub = table.loc[groups, col]
    return float(sub.max() - sub.min())


def evaluate(df: pd.DataFrame, attribute: str) -> dict:
    mf = MetricFrame(
        metrics={"n": count, "selection_rate": selection_rate,
                 "tpr": true_positive_rate, "fpr": false_positive_rate},
        y_true=df["y_true"], y_pred=df["y_pred"], sensitive_features=df[attribute],
    )
    table = mf.by_group
    table["positives"] = df.groupby(attribute)["y_true"].sum()
    table["base_rate"] = df.groupby(attribute)["y_true"].mean()

    groups, parity_ok, eo_ok = {}, [], []
    for group, row in table.iterrows():
        big_enough = group not in NOT_EVALUATED and row["n"] >= MIN_GROUP
        enough_churners = big_enough and row["positives"] >= MIN_POSITIVES
        groups[group] = {
            "n": int(row["n"]), "positives": int(row["positives"]),
            "base_rate": round(float(row["base_rate"]), 3),
            "selection_rate": round(float(row["selection_rate"]), 3),
            "tpr": round(float(row["tpr"]), 3), "fpr": round(float(row["fpr"]), 3),
            "status": "evaluated" if enough_churners else "insufficient",
        }
        if big_enough:
            parity_ok.append(group)
        if enough_churners:
            eo_ok.append(group)

    result = {"groups": groups}

    if len(parity_ok) >= 2:
        p = gap(table, parity_ok, "selection_rate")
        result["parity"] = {"gap": round(p, 3), "threshold": PARITY_THRESHOLD,
                            "status": "PASS" if p <= PARITY_THRESHOLD else "FAIL"}
    else:
        result["parity"] = {"gap": None, "status": "UNKNOWN", "reason": "fewer than 2 groups of 30+"}

    if len(eo_ok) >= 2:
        tpr_gap, fpr_gap = gap(table, eo_ok, "tpr"), gap(table, eo_ok, "fpr")
        e = max(tpr_gap, fpr_gap)
        result["equalized_odds"] = {"gap": round(e, 3), "tpr_gap": round(tpr_gap, 3),
                                    "fpr_gap": round(fpr_gap, 3), "threshold": EO_THRESHOLD,
                                    "status": "PASS" if e <= EO_THRESHOLD else "FAIL"}
    else:
        result["equalized_odds"] = {"gap": None, "status": "UNKNOWN",
                                    "reason": f"fewer than 2 groups with {MIN_POSITIVES}+ churners"}

    statuses = {result["parity"]["status"], result["equalized_odds"]["status"]}
    result["status"] = "FAIL" if "FAIL" in statuses else "UNKNOWN" if "UNKNOWN" in statuses else "PASS"
    return result


def main() -> int:
    p = argparse.ArgumentParser(description="Check fairness of predictions against fairness_audit.csv")
    p.add_argument("--predictions", type=Path, default=PREDICTIONS)
    p.add_argument("--audit", type=Path, default=AUDIT)
    p.add_argument("--report", type=Path, default=REPORT)
    args = p.parse_args()

    preds = pd.read_csv(args.predictions, dtype={"pseudo_id": str})
    preds = preds.rename(columns={pick(preds, Y_TRUE): "y_true", pick(preds, Y_PRED): "y_pred"})
    preds = preds[["pseudo_id", "y_true", "y_pred"]]

    if preds["y_pred"].nunique() < 2:
        print(f"Fairness: UNKNOWN - the model predicts only {preds['y_pred'].iloc[0]} for everyone; "
              "fairness gaps would be 0 by construction. Fix the model first.")
        return 1

    audit = pd.read_csv(args.audit, dtype=str)
    df = preds.merge(audit, on="pseudo_id", how="left", validate="one_to_one")
    no_audit = df[ATTRIBUTES].isna().any(axis=1)
    if no_audit.mean() > 0.05:
        raise ValueError(f"{int(no_audit.sum())} predictions have no audit row: "
                         "rebuild fairness_audit.csv with the same key")
    df = df.loc[~no_audit]

    results = {a: evaluate(df, a) for a in ATTRIBUTES}
    statuses = {r["status"] for r in results.values()}
    overall = "FAIL" if "FAIL" in statuses else "UNKNOWN" if "UNKNOWN" in statuses else "PASS"
    report = {"metrics": {"demographic_parity_gap": PARITY_THRESHOLD, "equalized_odds_gap": EO_THRESHOLD},
              "n_predictions": len(preds), "n_evaluated": len(df),
              "n_excluded_k_anonymity": int(no_audit.sum()),
              "attributes": results, "overall": overall}

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for attr, r in results.items():
        par, eo = r["parity"], r["equalized_odds"]
        print(f"\n{attr}: parity gap = {par['gap']} -> {par['status']} | "
              f"equalized odds gap = {eo['gap']} -> {eo['status']}")
        for g, m in r["groups"].items():
            print(f"  {g:<8} n={m['n']:<4} churners={m['positives']:<3} real={m['base_rate']:.2f} "
                  f"targeted={m['selection_rate']:.2f} TPR={m['tpr']:.2f} FPR={m['fpr']:.2f}  {m['status']}")
    print(f"\nFairness overall: {overall}  -> {args.report}")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
