from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

from src.config import K_ANONYMITY
from src.qp.pseudonymise import get_key, pseudonymise

CUSTOMERS = Path("data/raw/customers.csv")
TRAINING_SET = Path("data/processed/training_set.csv")
OUTPUT = Path("data/restricted/fairness_audit.csv")
PRIVACY_REPORT = Path("reports/privacy_report.json")

REF_DATE = pd.Timestamp("2025-11-12")
AGE_BINS = [18, 30, 45, 60, 200]
AGE_LABELS = ["18-29", "30-44", "45-59", "60+"]

COUNTRY_MAP = {
    "fr": "FR", "fra": "FR", "france": "FR",
    "de": "DE", "deu": "DE", "germany": "DE", "allemagne": "DE",
    "be": "BE", "bel": "BE", "belgium": "BE", "belgique": "BE",
    "es": "ES", "esp": "ES", "spain": "ES", "espagne": "ES",
}

K = K_ANONYMITY
QUASI_IDENTIFIERS = ["age_band", "country", "loyalty_tier"]
GENERALISED = "all"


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


def country_group(s: pd.Series) -> pd.Series:
    country = normalise_country(s)
    return country.where(country.isin(["FR", "unknown"]), "non-FR")


def normalise_tier(s: pd.Series) -> pd.Series:
    return s.astype("string").str.strip().str.lower().replace({"platinium": "platinum"})


def _class_size(df: pd.DataFrame) -> pd.Series:
    return df.groupby(QUASI_IDENTIFIERS)["pseudo_id"].transform("size")


def enforce_k_anonymity(df: pd.DataFrame, k: int = K) -> tuple[pd.DataFrame, dict]:
    df = df.copy()
    size = _class_size(df)
    report = {"k": k, "rows_before": len(df),
              "rows_below_k_before": int((size < k).sum()),
              "unique_rows_before": int((size == 1).sum())}

    for step, col in enumerate(["age_band", "country"], start=1):
        small = _class_size(df) < k
        df.loc[small, col] = GENERALISED
        report[f"step{step}_{col}_generalised"] = int(small.sum())

    small = _class_size(df) < k
    report["rows_removed"] = int(small.sum())
    df = df.loc[~small]
    report["rows_after"] = len(df)
    report["share_removed"] = round(report["rows_removed"] / max(report["rows_before"], 1), 4)
    report["k_min_after"] = int(_class_size(df).min()) if len(df) else None
    return df, report


def build(customers_path: Path, training_path: Path, key: bytes) -> tuple[pd.DataFrame, dict]:
    if not training_path.exists():
        raise FileNotFoundError(
            f"{training_path} not found"
        )
    c = pd.read_csv(customers_path, dtype=str, keep_default_na=False)
    c = c.drop_duplicates(subset="customer_id", keep="first")

    audit = pd.DataFrame({
        "pseudo_id": c["customer_id"].map(lambda i: pseudonymise(i, key)),
        "age_band": age_band(parse_mixed_date(c["birth_date"])),
        "country": country_group(c["country"]),
        "loyalty_tier": normalise_tier(c["loyalty_tier"]),
    })

    population = pd.read_csv(training_path, usecols=["pseudo_id"], dtype=str)["pseudo_id"]
    missing = set(population) - set(audit["pseudo_id"])
    if missing:
        raise ValueError(
            f"{len(missing)} training pseudo_ids have no customer: "
            "is everyone using the same SHOPFAST_PSEUDO_KEY?"
        )
    audit = audit[audit["pseudo_id"].isin(population)]
    audit, report = enforce_k_anonymity(audit)
    audit = audit.drop(columns="loyalty_tier")
    return audit.sort_values("pseudo_id").reset_index(drop=True), report


def main() -> None:
    p = argparse.ArgumentParser(description="Build fairness audit file from customers.csv and training_set.csv")
    p.add_argument("--customers", type=Path, default=CUSTOMERS)
    p.add_argument("--training-set", type=Path, default=TRAINING_SET)
    p.add_argument("--output", type=Path, default=OUTPUT)
    p.add_argument("--privacy-report", type=Path, default=PRIVACY_REPORT)
    args = p.parse_args()

    audit, report = build(args.customers, args.training_set, get_key())
    args.output.parent.mkdir(parents=True, exist_ok=True)
    audit.to_csv(args.output, index=False, lineterminator="\n")
    args.privacy_report.parent.mkdir(parents=True, exist_ok=True)
    args.privacy_report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"fairness_audit: {len(audit)} rows -> {args.output}")
    for col in ("age_band", "country"):
        print(f"  {col}: {audit[col].value_counts().sort_index().to_dict()}")
    print(f"k-anonymity (k>={report['k']}): {report['rows_below_k_before']} rows below k before, "
          f"{report['rows_removed']} removed ({report['share_removed']:.2%}), "
          f"k_min after = {report['k_min_after']} -> {args.privacy_report}")


if __name__ == "__main__":
    main()
