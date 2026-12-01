from __future__ import annotations

import subprocess
from pathlib import Path

import duckdb
import pandas as pd

from src.qp.pseudonymise import get_key, pseudonymise

ROOT_DIR = Path(__file__).resolve().parents[2]
DBT_DIR = ROOT_DIR / "dbt"
DB_PATH = ROOT_DIR / "data" / "processed" / "shopfast.duckdb"
OUT_TRAIN = ROOT_DIR / "data" / "processed" / "training_set.csv"
OUT_SCORING = ROOT_DIR / "data" / "processed" / "scoring_set.csv"


def run_dbt_for_date(ref_date: str) -> pd.DataFrame:
    cmd = [
        "dbt",
        "build",
        "--no-partial-parse",
        "--vars",
        f'{{"ref_date": "{ref_date}"}}',
    ]
    subprocess.run(cmd, cwd=DBT_DIR, check=True)
    con = duckdb.connect(str(DB_PATH), read_only=True)
    df = con.execute("SELECT * FROM main.ml_churn_training ORDER BY customer_id").df()
    con.close()
    return df


def transform_and_pseudonymise(df: pd.DataFrame, key: bytes, is_training: bool) -> pd.DataFrame:
    df = df.copy()

    # 1. Pseudonymisation HMAC-SHA256 et suppression de l'identifiant direct
    df["pseudo_id"] = df["customer_id"].apply(lambda cid: pseudonymise(cid, key))
    df = df.drop(columns=["customer_id"], errors="ignore")

    # 2. Suppression de la cible sur le jeu de scoring
    if not is_training and "is_churned" in df.columns:
        df = df.drop(columns=["is_churned"])

    # 3. Typage explicite pour garantir une sérialisation CSV 100 % déterministe
    int_cols = [
        "has_marketing_consent",
        "tenure_days",
        "orders_count_before_ref",
        "orders_last_12m",
        "recency_days",
    ]
    for col in int_cols:
        if col in df.columns:
            df[col] = df[col].fillna(0).astype(int)

    if is_training and "is_churned" in df.columns:
        df["is_churned"] = df["is_churned"].astype(int)

    for col in ["total_net_revenue_eur", "avg_basket_eur"]:
        if col in df.columns:
            df[col] = df[col].astype(float).round(2)

    # 4. Tri déterministe par pseudo_id et placement en première colonne
    df = df.sort_values(by="pseudo_id").reset_index(drop=True)
    cols = ["pseudo_id"] + [c for c in df.columns if c != "pseudo_id"]
    return df[cols]


def main() -> None:
    key = get_key()

    print("Exporting training set (ref_date = 2025-11-12)...")
    df_train_raw = run_dbt_for_date("2025-11-12")
    df_train = transform_and_pseudonymise(df_train_raw, key=key, is_training=True)
    OUT_TRAIN.parent.mkdir(parents=True, exist_ok=True)
    df_train.to_csv(OUT_TRAIN, index=False, lineterminator="\n", float_format="%.2f")
    print(f"Saved {OUT_TRAIN} ({len(df_train)} rows)")

    print("Exporting scoring set (ref_date = 2026-11-12)...")
    df_score_raw = run_dbt_for_date("2026-11-12")
    df_score = transform_and_pseudonymise(df_score_raw, key=key, is_training=False)
    df_score.to_csv(OUT_SCORING, index=False, lineterminator="\n", float_format="%.2f")
    print(f"Saved {OUT_SCORING} ({len(df_score)} rows)")


if __name__ == "__main__":
    main()