from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

CUSTOMERS = Path("data/raw/customers.csv")
DEFAULT_FILES = [Path("data/processed/training_set.csv"), Path("data/processed/scoring_set.csv")]

FORBIDDEN_COLUMNS = {
    "customer_id", "first_name", "last_name", "email", "phone", "address",
    "postal_code", "city", "birth_date", "country", "country_code", "age", "age_band", "iban",
}
PATTERNS = {
    "email": re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"),
    "phone": re.compile(r"(?:\+\d{2}|\b0)\s?[1-9](?:[\s.-]?\d{2}){4}\b"),
    "iban": re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){3,7}"),
}
PSEUDO_ID = re.compile(r"^[0-9a-f]{16}$")


def load_reference(customers_path: Path) -> tuple[set[str], set[str]]:
    c = pd.read_csv(customers_path, dtype=str, keep_default_na=False)
    ids = set(c["customer_id"].str.strip())
    names = set(pd.concat([c["first_name"], c["last_name"]]).str.strip().str.lower())
    return ids, {n for n in names if len(n) >= 3}


def check_file(path: Path, raw_ids: set[str], names: set[str]) -> list[str]:
    df = pd.read_csv(path, dtype=str, keep_default_na=False)
    problems: list[str] = []

    bad_cols = FORBIDDEN_COLUMNS & {c.lower() for c in df.columns}
    if bad_cols:
        problems.append(f"forbidden column(s): {sorted(bad_cols)}")

    if "pseudo_id" not in df.columns:
        problems.append("missing pseudo_id column")
    else:
        bad = df.loc[~df["pseudo_id"].str.match(PSEUDO_ID), "pseudo_id"]
        if len(bad):
            problems.append(f"{len(bad)} pseudo_id not pseudonymised, e.g. {bad.iloc[0]!r}")

    for col in df.columns:
        values = df[col].str.strip()
        for kind, pattern in PATTERNS.items():
            hits = values[values.str.contains(pattern)]
            if len(hits):
                problems.append(f"{kind} in column {col!r} ({len(hits)} rows), e.g. row {hits.index[0]}")
        if values.isin(raw_ids).any():
            problems.append(f"raw customer_id in column {col!r} ({values.isin(raw_ids).sum()} rows)")
        if values.str.lower().isin(names).any():
            problems.append(f"customer name in column {col!r} ({values.str.lower().isin(names).sum()} rows)")
    return problems


def main(argv: list[str]) -> int:
    files = [Path(a) for a in argv] or DEFAULT_FILES
    raw_ids, names = load_reference(CUSTOMERS)
    failed = False
    for path in files:
        if not path.exists():
            print(f"[FAIL] {path}: file not found")
            failed = True
            continue
        problems = check_file(path, raw_ids, names)
        if problems:
            failed = True
            print(f"[FAIL] {path}")
            for p in problems:
                print(f"       - {p}")
        else:
            print(f"[PASS] {path}: no direct identifier")
    if failed:
        print("PII gate: BLOCKED - training must not run.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
