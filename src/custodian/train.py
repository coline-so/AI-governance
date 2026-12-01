from __future__ import annotations

import json
import pickle
import subprocess
from pathlib import Path

import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src.custodian.manifest import MANIFEST_PATH, sha256_file
from src.qp.pii_check import main as run_pii_check

ROOT_DIR = Path(__file__).resolve().parents[2]
TRAIN_CSV = ROOT_DIR / "data" / "processed" / "training_set.csv"
MODEL_PATH = ROOT_DIR / "models" / "churn_model.pkl"
PREDICTIONS_PATH = ROOT_DIR / "reports" / "predictions.csv"
METRICS_PATH = ROOT_DIR / "reports" / "metrics.json"
SEED = 42


def get_git_commit() -> str:
    try:
        return subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT_DIR).decode().strip()
    except Exception:
        return "unknown"


def main() -> None:
    if run_pii_check([str(TRAIN_CSV)]) != 0:
        raise RuntimeError("PII gate failed on training_set.csv")

    df = pd.read_csv(TRAIN_CSV)

    actual_sha256 = sha256_file(TRAIN_CSV)
    if MANIFEST_PATH.exists():
        expected_sha256 = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))["training_set_sha256"]
        if actual_sha256 != expected_sha256:
            raise RuntimeError(f"SHA-256 mismatch: {actual_sha256} != {expected_sha256}")

    target_col = "is_churned"
    id_col = "pseudo_id"
    cat_cols = ["loyalty_tier"]
    num_cols = [
        "has_marketing_consent",
        "tenure_days",
        "orders_count_before_ref",
        "orders_last_12m",
        "total_net_revenue_eur",
        "avg_basket_eur",
        "recency_days",
    ]

    X = df[cat_cols + num_cols]
    y = df[target_col].astype(int)

    preprocessor = ColumnTransformer(
        transformers=[
            ("cat", OneHotEncoder(handle_unknown="ignore"), cat_cols),
            ("num", StandardScaler(), num_cols),
        ]
    )

    pipeline = Pipeline(
        steps=[
            ("prep", preprocessor),
            ("clf", LogisticRegression(class_weight="balanced", random_state=SEED, max_iter=1000)),
        ]
    )

    cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=SEED)
    y_pred_oof = cross_val_predict(pipeline, X, y, cv=cv, method="predict")
    y_prob_oof = cross_val_predict(pipeline, X, y, cv=cv, method="predict_proba")[:, 1]

    metrics = {
        "git_commit": get_git_commit(),
        "training_set_sha256": actual_sha256,
        "random_seed": SEED,
        "n_rows_total": int(len(df)),
        "n_predicted_churn": int(y_pred_oof.sum()),
        "accuracy": round(float(accuracy_score(y, y_pred_oof)), 4),
        "f1_score": round(float(f1_score(y, y_pred_oof)), 4),
        "roc_auc": round(float(roc_auc_score(y, y_prob_oof)), 4),
    }

    pipeline.fit(X, y)
    MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(pipeline, f)

    PREDICTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    preds_df = pd.DataFrame(
        {
            id_col: df[id_col],
            target_col: y,
            "predicted_churn": y_pred_oof,
            "churn_probability": y_prob_oof.round(4),
        }
    )
    preds_df.to_csv(PREDICTIONS_PATH, index=False, lineterminator="\n")

    METRICS_PATH.parent.mkdir(parents=True, exist_ok=True)
    METRICS_PATH.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("Training complete! Metrics:", json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()