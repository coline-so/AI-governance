"""Check governance/raci.csv: exactly one Accountable (A) per task (approval_workflow.md, section 3).

Usage: python governance/check_raci.py   (exit code 1 if the RACI is invalid)
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

RACI = Path(__file__).resolve().parent / "raci.csv"
VALID = {"A", "R", "C", "I", "-"}


def check(path: Path = RACI) -> list[str]:
    errors = []
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    if not rows:
        return [f"{path} is empty"]
    for row in rows:
        task = row.pop("task")
        letters = {role: set(v.strip().split("/")) for role, v in row.items()}
        bad = {role: v for role, v in letters.items() if not v <= VALID}
        if bad:
            errors.append(f"{task}: invalid value(s) {bad}")
        accountable = [role for role, v in letters.items() if "A" in v]
        if len(accountable) != 1:
            errors.append(f"{task}: {len(accountable)} accountable (A) - exactly 1 required")
    return errors


def main() -> int:
    errors = check()
    for e in errors:
        print("FAIL", e)
    print("RACI CHECK:", "PASSED" if not errors else f"FAILED ({len(errors)} problems)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
