## ShopFast churn model — Data Custodian & Governance Pipeline

A governed pipeline that builds a pseudonymised churn training set from ShopFast's raw exports, trains a model on it, and checks privacy, quality, fairness and drift before anyone can approve the model.

**Current status:** every technical check passes; the governance verdict is **NO-GO** (fairness gap on age band, D5), and the model does not beat chance because the data carries no churn signal. Details in [`docs/model_card.md`](docs/model_card.md).

### 1. Architecture & Privacy-by-Design (GDPR)
- **Warehouse & Transformations (`dbt` + DuckDB):** raw tables (`customers`, `orders`, `payments`) are cleaned in staging views (`stg_*`), consolidated into `dim_customers` and `fct_orders`, and aggregated into the point-in-time feature table `ml_churn_training`: **active customers only** (at least one non-cancelled order in the 12 months before `ref_date`, D1), with **rolling 12-month features** so the training set (2025) and scoring set (2026) stay comparable (D6).
- **Pseudonymisation (HMAC-SHA256, D8):** `customer_id` is replaced by a keyed 16-character hexadecimal `pseudo_id` using `SHOPFAST_PSEUDO_KEY`, stored only outside Git (`.env` / GitHub Secrets).
- **No geographic features (D3):** `country` and `country_code` are excluded from `ml_churn_training`, the RBAC view and the model. Age and country live only in the restricted fairness audit file, k-anonymised with k ≥ 5 (D4).
- **Time-bound RBAC (`gov.v_ds_churn_training`):** Data Science read access expires after **90 days** (`tests/test_access.py`).
- **Executable data contract (ODCS v3.0.2):** schema, uniqueness, active-customer scope and business bounds are enforced by `governance/churn_contract.yaml` (`datacontract lint` + `datacontract test`).
- **Thresholds in one place:** `src/config.py` (k-anonymity, fairness, drift), mirroring `governance/decisions.md`.

### 2. Running the pipeline
Requires **Python 3.12** (`python check_setup.py` checks the whole setup).

```powershell
py -3.12 -m venv .venv            # or: uv venv -p 3.12 .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env       # then paste the team key (shared outside Git)
.\run_all.ps1                     # add -Strict to fail the run on a NO-GO verdict
```

`run_all.ps1` (also run by the GitHub CI) does two things:

| Technical checks: stop the run on failure | Governance gates: produce a verdict |
|---|---|
| dbt build + schema tests, dbt governance check (description + owner) | Fairness, D5: parity ≤ 0.10, equalized odds ≤ 0.15 |
| Rebuild + SHA-256 check against `data/manifests/training_set.json` | Drift, D6: PSI warning 0.10, block 0.25 |
| Unit tests (`tests/`): each control is tested on good and bad data | → `reports/governance_verdict.json`: **GO** / **NO-GO** |
| Data contract, PII gate, k-anonymity, RACI check | |

A NO-GO does not crash the pipeline: it blocks approval (`governance/approval_workflow.md`). The rebuild only matches the manifest with the team's exact key.

### 3. Outputs
- `data/processed/` — pseudonymised training and scoring sets (git-ignored); `data/restricted/` — fairness audit file (git-ignored).
- `models/churn_model.pkl`, `reports/metrics.json` — model and out-of-fold metrics.
- `reports/fairness_report.json`, `drift_report.json`, `privacy_report.json`, `governance_verdict.json` — aggregated reports (no row-level data; `reports/predictions.csv` is git-ignored).

### 4. Data quality notes (see `docs/datasheet.md`)
- **Scope:** 938 active customers at `ref_date = 2025-11-12` (115 churned, 12.3%); 997 at `ref_date = 2026-11-12` (scoring set). Accounts with an invalid `signup_date`, or without a non-cancelled order in the previous 12 months, are out of scope.
- **Returned orders count as orders; cancelled orders do not** (glossary, D1).
- **Negative revenue (refund edge case):** one customer has a negative `net_revenue_last_12m_eur` and `avg_basket_last_12m_eur` (-41.58 EUR) because refunds exceed gross orders in the window. Kept as a legitimate case and bounded in the contract (`>= -500 EUR`).

### 5. Governance documents
`governance/decisions.md` (D1–D8, the Owner's choices), `governance/approval_workflow.md` (who signs, what blocks), `governance/approval_record.md` (signatures), `governance/raci.csv`, `governance/ai_act_risk_memo.md`, `docs/datasheet.md`, `docs/model_card.md`.
