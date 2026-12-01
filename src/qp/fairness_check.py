from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import pandas as pd
from fairlearn.metrics import MetricFrame, count, false_positive_rate, true_positive_rate

PREDICTIONS = Path("reports/predictions.csv")
AUDIT = Path("data/restricted/fairness_audit.csv")
REPORT = Path("reports/fairness_report.json")

ATTRIBUTES = ["age_band", "country"]
THRESHOLD = 0.15
MIN_GROUP = 30
MIN_POSITIVES = 10
NOT_EVALUATED = {"unknown", "all"}

def evaluate(df: pd.DataFrame, attribute: str) -> dict:
    mf = MetricFrame(
        metrics={"n": count, "tpr": true_positive_rate, "fpr": false_positive_rate},
        y_true=df["y_true"], y_pred=df["y_pred"], sensitive_features=df[attribute],
    )
    table = mf.by_group
    table["positives"] = df.groupby(attribute)["y_true"].sum()

    groups, eligible = {}, []
    for group, row in table.iterrows():
        ok = group not in NOT_EVALUATED and row["n"] >= MIN_GROUP and row["positives"] >= MIN_POSITIVES
        groups[group] = {
            "n": int(row["n"]), "positives": int(row["positives"]),
            "tpr": round(float(row["tpr"]), 3), "fpr": round(float(row["fpr"]), 3),
            "status": "evaluated" if ok else "insufficient",
        }
        if ok:
            eligible.append(group)

    if len(eligible) < 2:
        return {"groups": groups, "gap": None, "status": "UNKNOWN",
                "reason": "fewer than 2 groups large enough to compare"}

    sub = table.loc[eligible]
    tpr_gap = float(sub["tpr"].max() - sub["tpr"].min())
    fpr_gap = float(sub["fpr"].max() - sub["fpr"].min())
    gap = max(tpr_gap, fpr_gap)
    return {
        "groups": groups,
        "tpr_gap": round(tpr_gap, 3), "fpr_gap": round(fpr_gap, 3),
        "gap": round(gap, 3), "threshold": THRESHOLD,
        "status": "PASS" if gap <= THRESHOLD else "FAIL",
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Check fairness of predictions against fairness_audit.csv")
    p.add_argument("--predictions", type=Path, default=PREDICTIONS)
    p.add_argument("--audit", type=Path, default=AUDIT)
    p.add_argument("--report", type=Path, default=REPORT)
    args = p.parse_args()

    preds = pd.read_csv(args.predictions, dtype={"pseudo_id": str})
    audit = pd.read_csv(args.audit, dtype=str)
    df = preds.merge(audit, on="pseudo_id", how="left", validate="one_to_one")
    no_audit = df[ATTRIBUTES].isna().any(axis=1)
    if no_audit.mean() > 0.05:
        raise ValueError(f"{int(no_audit.sum())} predictions have no audit row: "
                         "rebuild fairness_audit.csv with the same key")
    df = df.loc[~no_audit]

    results = {a: evaluate(df, a) for a in ATTRIBUTES}
    overall = "FAIL" if any(r["status"] == "FAIL" for r in results.values()) else "PASS"
    report = {"metric": "equalized_odds_gap", "threshold": THRESHOLD,
              "n_predictions": len(preds), "n_evaluated": len(df),
              "n_excluded_k_anonymity": int(no_audit.sum()),
              "attributes": results, "overall": overall}

    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    for attr, r in results.items():
        print(f"\n{attr}: gap = {r['gap']}  -> {r['status']}")
        for g, m in r["groups"].items():
            print(f"  {g:<8} n={m['n']:<4} churners={m['positives']:<3} "
                  f"TPR={m['tpr']:.2f} FPR={m['fpr']:.2f}  {m['status']}")
    print(f"\nFairness overall: {overall}  -> {args.report}")
    return 1 if overall == "FAIL" else 0


if __name__ == "__main__":
    sys.exit(main())
