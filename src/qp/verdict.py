"""Governance verdict (GO / NO-GO) from the fairness and drift reports.

The pipeline's technical steps either pass or stop the run. The governance
gates are different: a failing fairness or drift gate is a valid result that
blocks *approval* (governance/approval_workflow.md, sections 1-2), not the run.
This script turns the reports into one verdict, written to
reports/governance_verdict.json.

Exit code: 0 by default; with --strict, 1 on NO-GO (use it in a release job).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from src.config import DEMOGRAPHIC_PARITY_MAX_GAP, EQUALIZED_ODDS_MAX_GAP, PSI_ALERT

FAIRNESS = Path("reports/fairness_report.json")
DRIFT = Path("reports/drift_report.json")
METRICS = Path("reports/metrics.json")
OUTPUT = Path("reports/governance_verdict.json")


def build(fairness: dict, drift: dict, metrics: dict) -> dict:
    blockers, warnings = [], []

    for attr, r in fairness["attributes"].items():
        for name, key, limit in (("demographic parity", "parity", DEMOGRAPHIC_PARITY_MAX_GAP),
                                 ("equalized odds", "equalized_odds", EQUALIZED_ODDS_MAX_GAP)):
            gate = r[key]
            if gate["status"] == "FAIL":
                blockers.append(f"D5 fairness: {name} gap on {attr} = {gate['gap']} > {limit}")
            elif gate["status"] == "UNKNOWN":
                blockers.append(f"D5 fairness: {name} on {attr} could not be evaluated ({gate.get('reason')})")
        small = [g for g, m in r["groups"].items() if m["status"] == "insufficient"]
        if small:
            warnings.append(f"D5 fairness: groups not evaluated on {attr} (too small or excluded): {small}")

    for col, f in drift["features"].items():
        if f["status"] == "ALERT":
            blockers.append(f"D6 drift: PSI on {col} = {f['psi']} >= {PSI_ALERT}")
        elif f["status"] == "WARN":
            warnings.append(f"D6 drift: PSI on {col} = {f['psi']} (warning)")

    auc = metrics.get("roc_auc")
    if auc is not None and auc <= 0.5:
        warnings.append(f"Model quality: out-of-fold ROC-AUC = {auc}, no better than chance "
                        "(no documented threshold: Owner go/no-go decision)")

    return {
        "verdict": "NO-GO" if blockers else "GO",
        "meaning": ("approval blocked: Quality & Privacy cannot sign (approval_workflow.md section 2)"
                    if blockers else "governance gates passed: approval can proceed to signatures"),
        "blockers": blockers,
        "warnings": warnings,
        "training_set_sha256": metrics.get("training_set_sha256"),
        "git_commit": metrics.get("git_commit"),
    }


def main() -> int:
    p = argparse.ArgumentParser(description="Compute the GO / NO-GO governance verdict")
    p.add_argument("--strict", action="store_true", help="exit 1 on NO-GO")
    args = p.parse_args()

    verdict = build(*(json.loads(path.read_text(encoding="utf-8")) for path in (FAIRNESS, DRIFT, METRICS)))
    OUTPUT.write_text(json.dumps(verdict, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    print(f"Governance verdict: {verdict['verdict']} - {verdict['meaning']}")
    for b in verdict["blockers"]:
        print(f"  BLOCKER  {b}")
    for w in verdict["warnings"]:
        print(f"  warning  {w}")
    print(f"-> {OUTPUT}")
    return 1 if args.strict and verdict["blockers"] else 0


if __name__ == "__main__":
    sys.exit(main())
