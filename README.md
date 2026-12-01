## Data Custodian & Governance Pipeline

### 1. Architecture & Privacy-by-Design (GDPR / CTP4)
- **Warehouse & Transformations (`dbt` + DuckDB):** Raw tables (`customers`, `orders`, `payments`) are cleaned in staging views (`stg_*`), consolidated into `dim_customers` and `fct_orders`, and aggregated into the point-in-time feature table `ml_churn_training`.
- **Pseudonymisation (`HMAC-SHA256`):** Direct customer identifiers (`customer_id`) are replaced with a keyed 16-character hexadecimal `pseudo_id` using `SHOPFAST_PSEUDO_KEY` (stored strictly outside Git in `.env` / GitHub Secrets).
- **Geographic Feature Exclusion (Decision D3):** `country` and `country_code` are excluded from `ml_churn_training`, the RBAC view, and model features to prevent geographic proxy bias.
- **Time-Bound RBAC (`gov.v_ds_churn_training`):** Data Science read access is enforced via DuckDB SQL grants that automatically expire after **90 days** (`tests/test_access.py`).
- **Executable Data Contract (`ODCS v3.0.2`):** Schema, types, uniqueness, and business bounds are enforced via `governance/churn_contract.yaml` (`datacontract lint` and `datacontract test`).

### 2. Reproducing the Pipeline
1. Copy `.env.example` to `.env` and set `SHOPFAST_PSEUDO_KEY`.
2. Activate the virtual environment and run the end-to-end pipeline via `.\run_all.ps1`.
3. Verify that `verify_rebuild` prints `PASS: Rebuilt training set is bit-for-bit identical to manifest.`

### 3. Data Quality Notes & Edge Cases (Datasheet)
- **Invalid `signup_date` records excluded:** Raw customer records with unparseable/NULL `signup_date` values are excluded by the temporal eligibility filter (`signup_date < ref_date`) to prevent data leakage and invalid tenure calculations (`1,132` eligible rows at `ref_date = 2025-11-12`; `1,134` at `ref_date = 2026-11-12`).
- **Negative cumulative net revenue (refund edge case):** One customer in the training set exhibits a negative `total_net_revenue_eur` and `avg_basket_eur` because recorded refunds exceed valid gross orders within the observation window. This legitimate business case is preserved in the data and bounded in `governance/churn_contract.yaml` (`>= -500 EUR`).