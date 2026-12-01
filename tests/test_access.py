from __future__ import annotations

from pathlib import Path
import duckdb
import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
RBAC_SQL = ROOT_DIR / "src" / "custodian" / "rbac_starter.sql"
TRAINING_CSV = ROOT_DIR / "data" / "processed" / "training_set.csv"

FORBIDDEN_PII_COLUMNS = {
    "customer_id",
    "email",
    "first_name",
    "last_name",
    "phone",
    "postal_code",
    "birth_date",
}


@pytest.fixture
def con():
    assert TRAINING_CSV.exists(), f"Missing {TRAINING_CSV}. Run export_training_set first."
    assert RBAC_SQL.exists(), f"Missing {RBAC_SQL}."

    db = duckdb.connect(":memory:")
    sql_script = RBAC_SQL.read_text(encoding="utf-8").replace(
        "data/processed/training_set.csv", TRAINING_CSV.as_posix()
    )
    db.execute(sql_script)
    yield db
    db.close()


def test_data_science_view_active_access(con):
    rows = con.execute("SELECT COUNT(*) FROM governance.v_ds_churn_training").fetchone()[0]
    assert rows > 0, "La vue v_ds_churn_training devrait retourner des données tant que l'accès est valide."


def test_no_direct_pii_exposed_in_view(con):
    cols_info = con.execute("DESCRIBE governance.v_ds_churn_training").fetchall()
    exposed_cols = {row[0] for row in cols_info}

    leaked = FORBIDDEN_PII_COLUMNS.intersection(exposed_cols)
    assert not leaked, f"Colonnes PII interdites exposées dans la vue : {leaked}"
    assert "pseudo_id" in exposed_cols


def test_data_science_access_expires_after_90_days(con):
    con.execute("""
        UPDATE governance.access_grants
        SET granted_at = CURRENT_TIMESTAMP - INTERVAL '91 days',
            expires_at = CURRENT_TIMESTAMP - INTERVAL '1 day'
        WHERE role_name = 'data_science'
    """)
    rows_after_expiry = con.execute("SELECT COUNT(*) FROM governance.v_ds_churn_training").fetchone()[0]
    assert rows_after_expiry == 0, "L'accès expiré (> 90 jours) aurait dû bloquer l'accès aux données."