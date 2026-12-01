from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from src.qp.pseudonymise import get_key, pseudonymise

CUSTOMERS = Path("data/raw/customers.csv")
TRAINING_SET = Path("data/processed/training_set.csv")
OUTPUT = Path("data/restricted/fairness_audit.csv")

REF_DATE = pd.Timestamp("2025-11-12")
AGE_BINS = [18, 30, 45, 60, 200]
AGE_LABELS = ["18-29", "30-44", "45-59", "60+"]

COUNTRY_MAP = {
    "fr": "FR", "fra": "FR", "france": "FR",
    "de": "DE", "deu": "DE", "germany": "DE", "allemagne": "DE",
    "be": "BE", "bel": "BE", "belgium": "BE", "belgique": "BE",
    "es": "ES", "esp": "ES", "spain": "ES", "espagne": "ES",
}


def parse_mixed_date(s: pd.Series) -> pd.Series:
    s = s.astype("string").str.strip()
    out = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    for fmt in ("%Y/%m/%d", "%d/%m/%Y", "%m-%d-%Y"):
        out = out.fillna(pd.to_datetime(s, format=fmt, errors="coerce"))
    return out


def age_band(birth: pd.Series, at: pd.Timestamp = REF_DATE) -> pd.Series:
    age = (at - birth).dt.days / 365.25
    bands = pd.cut(age, bins=AGE_BINS, labels=AGE_LABELS, right=False)
    return bands.astype("string").fillna("unknown")


def normalise_country(s: pd.Series) -> pd.Series:
    return s.astype("string").str.strip().str.lower().map(COUNTRY_MAP).fillna("unknown")


def build(customers_path: Path, training_path: Path, key: bytes) -> pd.DataFrame:
    if not training_path.exists():
        raise FileNotFoundError(
            f"{training_path} not found: run the Custodian pipeline first "
            "(the audit file must match the training population)."
        )
    c = pd.read_csv(customers_path, dtype=str, keep_default_na=False)
    c = c.drop_duplicates(subset="customer_id", keep="first")

    audit = pd.DataFrame({
        "pseudo_id": c["customer_id"].map(lambda i: pseudonymise(i, key)),
        "age_band": age_band(parse_mixed_date(c["birth_date"])),
        "country": normalise_country(c["country"]),
    })

    population = pd.read_csv(training_path, usecols=["pseudo_id"], dtype=str)["pseudo_id"]
    missing = set(population) - set(audit["pseudo_id"])
    if missing:
        raise ValueError(
            f"{len(missing)} training pseudo_ids have no customer: "
            "is everyone using the same SHOPFAST_PSEUDO_KEY?"
        )
    audit = audit[audit["pseudo_id"].isin(population)]
    return audit.sort_values("pseudo_id").reset_index(drop=True)


def main() -> None:
    p = argparse.ArgumentParser(description="Build fairness audit file from customers.csv and training_set.csv")
    p.add_argument("--customers", type=Path, default=CUSTOMERS)
    p.add_argument("--training-set", type=Path, default=TRAINING_SET)
    p.add_argument("--output", type=Path, default=OUTPUT)
    args = p.parse_args()

    audit = build(args.customers, args.training_set, get_key())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    audit.to_csv(args.output, index=False, lineterminator="\n")

    print(f"fairness_audit: {len(audit)} rows -> {args.output}")
    for col in ("age_band", "country"):
        print(f"  {col}: {audit[col].value_counts().sort_index().to_dict()}")


if __name__ == "__main__":
    main()
