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
    "country_code",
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
    rows = con.execute("SELECT * FROM gov.v_ds_churn_training").fetchall()
    assert len(rows) > 0, "Expected active access within 90-day window"


def test_no_direct_pii_exposed_in_view(con):
    cols = {
        row[0].lower()
        for row in con.execute("DESCRIBE gov.v_ds_churn_training").fetchall()
    }
    leaked = FORBIDDEN_PII_COLUMNS & cols
    assert not leaked, f"Forbidden PII/sensitive columns exposed: {leaked}"
    assert "pseudo_id" in cols


def test_data_science_access_expires_after_90_days(con):
    con.execute(
        """
        UPDATE gov.access_grants
        SET expires_at = CURRENT_DATE - INTERVAL '1 day'
        WHERE role_name = 'role_data_science'
        """
    )
    rows = con.execute("SELECT * FROM gov.v_ds_churn_training").fetchall()
    assert len(rows) == 0, "Expected 0 rows once the 90-day grant has expired"