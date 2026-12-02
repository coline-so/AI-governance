"""Privacy controls: PII gate, pseudonymisation and k-anonymity (decisions.md D4, D8).

Each control is tested both ways: clean data must pass, bad data must be caught.
Runs on small synthetic data, so it needs neither the real key nor a dbt build.
"""
from __future__ import annotations

import pandas as pd
import pytest

from src.config import K_ANONYMITY
from src.qp.fairness_audit import enforce_k_anonymity
from src.qp.pii_check import check_file, load_reference
from src.qp.pseudonymise import get_key, pseudonymise

KEY = b"test-key-not-the-real-one"


@pytest.fixture
def customers(tmp_path):
    path = tmp_path / "customers.csv"
    pd.DataFrame({
        "customer_id": ["10423", "11233"],
        "first_name": ["Camille", "Jean"],
        "last_name": ["Durand", "Moreau"],
    }).to_csv(path, index=False)
    return load_reference(path)


def write(tmp_path, df):
    path = tmp_path / "dataset.csv"
    df.to_csv(path, index=False)
    return path


def clean_rows():
    return pd.DataFrame({
        "pseudo_id": [pseudonymise("10423", KEY), pseudonymise("11233", KEY)],
        "loyalty_tier": ["gold", "silver"],
        "recency_days": [12, 140],
    })


# --- PII gate -----------------------------------------------------------------

def test_pii_gate_passes_clean_pseudonymised_data(tmp_path, customers):
    assert check_file(write(tmp_path, clean_rows()), *customers) == []


@pytest.mark.parametrize("column", ["customer_id", "email", "birth_date", "country", "age_band"])
def test_pii_gate_blocks_forbidden_columns(tmp_path, customers, column):
    df = clean_rows().assign(**{column: "x"})
    problems = check_file(write(tmp_path, df), *customers)
    assert any("forbidden column" in p for p in problems)


@pytest.mark.parametrize("value, kind", [
    ("camille.durand@example.com", "email"),
    ("+33 6 12 34 56 78", "phone"),
    ("FR76 3000 6000 0112 3456 7890 189", "iban"),
    ("10423", "raw customer_id"),
    ("Camille", "customer name"),
])
def test_pii_gate_blocks_identifiers_hidden_in_values(tmp_path, customers, value, kind):
    df = clean_rows().assign(note=[value, ""])
    problems = check_file(write(tmp_path, df), *customers)
    assert any(kind in p for p in problems), problems


def test_pii_gate_blocks_non_pseudonymised_ids(tmp_path, customers):
    df = clean_rows().assign(pseudo_id=["10423", "abc"])
    problems = check_file(write(tmp_path, df), *customers)
    assert any("not pseudonymised" in p for p in problems)


# --- Pseudonymisation (D8) ------------------------------------------------------

def test_pseudonym_is_deterministic_16_hex_and_keyed():
    p = pseudonymise("10423", KEY)
    assert p == pseudonymise(" 10423 ", KEY)          # stable, whitespace-insensitive
    assert len(p) == 16 and all(c in "0123456789abcdef" for c in p)
    assert p != pseudonymise("10423", b"another-key")  # depends on the secret key


def test_missing_key_stops_pseudonymisation(monkeypatch):
    import src.qp.pseudonymise as module
    monkeypatch.delenv("SHOPFAST_PSEUDO_KEY", raising=False)
    monkeypatch.setattr(module, "load_dotenv", lambda *a, **k: False)  # ignore the local .env
    with pytest.raises(RuntimeError):
        get_key()


# --- k-anonymity (D4) -------------------------------------------------------------

def audit_rows(n, age_band, country, tier):
    return pd.DataFrame({
        "pseudo_id": [f"{age_band}{country}{tier}{i}" for i in range(n)],
        "age_band": age_band, "country": country, "loyalty_tier": tier,
    })


def test_k_anonymity_keeps_large_groups_untouched():
    df = pd.concat([audit_rows(6, "18-29", "FR", "gold"), audit_rows(5, "60+", "non-FR", "gold")])
    out, report = enforce_k_anonymity(df)
    assert len(out) == 11 and report["rows_removed"] == 0
    assert set(out["age_band"]) == {"18-29", "60+"}


def test_k_anonymity_generalises_then_removes_small_groups():
    df = pd.concat([
        audit_rows(10, "30-44", "FR", "gold"),
        audit_rows(3, "60+", "FR", "silver"),     # too small, but 3+2 merge once generalised
        audit_rows(2, "18-29", "FR", "silver"),
        audit_rows(1, "45-59", "non-FR", "platinum"),  # unique, cannot be rescued: removed
    ])
    out, report = enforce_k_anonymity(df)
    sizes = out.groupby(["age_band", "country", "loyalty_tier"]).size()
    assert sizes.min() >= K_ANONYMITY
    assert report["rows_removed"] == 1
    assert report["k_min_after"] >= K_ANONYMITY
