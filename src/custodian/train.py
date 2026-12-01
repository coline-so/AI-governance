from __future__ import annotations

import json
import pickle
import subprocess
from pathlib import Path

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.custodian.manifest import MANIFEST_PATH, TRAINING_CSV, sha256_file

ROOT_DIR = Path(__file__).resolve().parents[2]
MODEL_OUT = ROOT_DIR / "models" / "churn_model.pkl"
PREDICTIONS_OUT = ROOT_DIR / "reports" / "predictions.csv"
METRICS_OUT = ROOT_DIR / "reports" / "metrics.json"

FORBIDDEN_PII_COLUMNS = {
    "customer_id", "email", "first_name", "last_name", "phone", "postal_code", "birth_date"
}


def check_guards(df: pd.DataFrame) -> str:
    # Garde 1 : Vérification de l'empreinte du manifest
    if not MANIFEST_PATH.exists():
        raise RuntimeError(f"Manifest introuvable : {MANIFEST_PATH}")
    with open(MANIFEST_PATH, "r", encoding="utf-8") as f:
        manifest = json.load(f)

    actual_hash = sha256_file(TRAINING_CSV)
    if actual_hash != manifest["training_set_sha256"]:
        raise RuntimeError(
            f"INTEGRITY ERROR: SHA-256 mismatch ({actual_hash} != {manifest['training_set_sha256']})"
        )

    # Garde 2 : Contrôle PII (aucun identifiant direct toléré)
    leaked = FORBIDDEN_PII_COLUMNS.intersection(set(df.columns))
    if leaked:
        raise RuntimeError(f"PRIVACY ERROR: Direct identifiers found in training set: {leaked}")

    return actual_hash


def get_git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT_DIR).decode().strip()
    except Exception:
        return "unknown"


def main() -> None:
    df = pd.read_csv(TRAINING_CSV)
    dataset_hash = check_guards(df)

    target_col = "is_churned"
    feature_cols = [c for c in df.columns if c not in ["pseudo_id", target_col]]

    X = df[feature_cols]
    y = df[target_col].astype(int)

    cat_cols = [c for c in feature_cols if X[c].dtype == "object"]
    num_cols = [c for c in feature_cols if c not in cat_cols]

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", StandardScaler(), num_cols),
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
        ]
    )

    clf = Pipeline(
        steps=[
            ("prep", preprocessor),
            ("model", LogisticRegression(random_state=42, max_iter=1000)),
        ]
    )

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, stratify=y
    )
    clf.fit(X_train, y_train)

    y_pred = clf.predict(X_test)
    y_proba = clf.predict_proba(X_test)[:, 1]

    metrics = {
        "git_commit": get_git_commit(),
        "training_set_sha256": dataset_hash,
        "random_seed": 42,
        "n_rows_total": int(len(df)),
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_proba)), 4),
    }

    MODEL_OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(MODEL_OUT, "wb") as f:
        pickle.dump(clf, f)

    df_preds = df[["pseudo_id", "country_code", "is_churned"]].copy()
    df_preds["predicted_churn"] = clf.predict(X)
    df_preds["churn_probability"] = clf.predict_proba(X)[:, 1].round(4)
    PREDICTIONS_OUT.parent.mkdir(parents=True, exist_ok=True)
    df_preds.to_csv(PREDICTIONS_OUT, index=False)

    with open(METRICS_OUT, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2)

    print("Training complete! Metrics:", json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()