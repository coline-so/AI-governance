# Datasheet — ShopFast churn training set

Following the *Datasheets for Datasets* format (Gebru et al.). Author: Wassim (Steward) · Date: 2026-12-02 · Status: complete — figures from the current build (dataset fingerprint `db50ba62...`, `data/manifests/training_set.json`).

Schema reference: `governance/contracts/training_set.yml`, aligned with the executable ODCS contract `governance/churn_contract.yaml` (checked on every run by `datacontract test`). Terms in `code` are defined in `dbt/models/glossary.md`.

## Motivation

This dataset exists to **predict customer churn** so ShopFast's Marketing team can send loyalty / retention offers to the customers most likely to leave — before they actually do. It is not used for pricing, credit, access to a service, or any automated decision without human review (see `governance/ai_act_risk_memo.md`, §6, "Forbidden uses").

## Composition

One row = one customer account that is an `active_customer` (see glossary) as of the frozen reference date **2025-11-12**: at least one non-cancelled order in the 365 days before that date (`decisions.md` D1). Each row holds:

- 6 behaviour features computed strictly **before** the cutoff date: `loyalty_tier`, `has_marketing_consent`, `orders_last_12m`, `net_revenue_last_12m_eur`, `avg_basket_last_12m_eur`, `recency_days` — see `training_set.yml` for the exact list and types. Order-based features use a **rolling 12-month window**, so the training set (2025) and the scoring set (2026) describe the same length of history; the earlier cumulative features (`tenure_days`, `orders_count_before_ref`, `total_net_revenue_eur`) grew mechanically between the two dates and put the drift check in ALERT by construction (D6);
- 1 pseudonymised join key (`pseudo_id`);
- 1 label, `is_churned` (`0`/`1`), computed **after** the cutoff, following the model's 12-month (365-day) window (`decisions.md` D1) — now the **same** definition as the glossary's `churned_customer` (no more distinct generic vs. model-specific window: one term, one definition across the project).

Row count: **938** active customer accounts, of which **115 (12.3%)** are churned (`reports/metrics.json`). The scoring set (`ref_date = 2026-11-12`) holds 997 active accounts. The first build (1,132 rows) took every account signed up before the cutoff, including customers with no order at all, which contradicted D1; it was corrected by the Custodian.

## Collection process

Built entirely from two ShopFast operational exports: `data/raw/customers.csv` and `data/raw/orders.csv` (payments are joined in only to compute `net_revenue_eur` upstream, in `fct_orders`). Date coverage: **January 2025 → November 2026**. No data is collected directly from customers for this dataset; it is a byproduct of normal purchase and account activity.

## Preprocessing / cleaning / labeling

The dbt staging layer (`stg_customers`, `stg_orders`) and the training-set build correct, in order:

- **4 date formats** mixed in the raw files, normalised to ISO dates (`%Y-%m-%d`, `%Y/%m/%d`, `%d/%m/%Y`, `%m-%d-%Y` — see `dbt/macros`/`stg_customers.sql`);
- malformed / inconsistent order **statuses**, normalised to a fixed set (`pending`, `shipped`, `delivered`, `cancelled`, `returned`);
- **8 duplicate customer accounts** (same email, different `customer_id`), deduplicated by keeping the earliest signup;
- **14 orders referencing an unknown customer**, dropped;
- **11 orders with no date**, dropped (can't be placed before or after any cutoff);
- **5 orders dated in 2027** (after the data's actual end date, a data-entry error), dropped;
- **cancelled orders** (`status = 'cancelled'`), excluded from every revenue and "last order" computation, so a cancelled order never makes a customer look more active than they are. **Returned** orders are kept, as in the glossary and D1 (their refund is already netted out in `net_revenue_eur`).

## Personal data

- The identifier is **pseudonymised**: `customer_id` → `pseudo_id` via a keyed HMAC-SHA256 (`decisions.md` D8), not a plain hash, so it cannot be brute-forced from guessed identifiers.
- **Direct identifiers are removed entirely**, not just masked: no name, email, phone, address or raw `customer_id` ever reaches this table (`training_set.yml`, `forbidden_columns`).
- **Age and country are not in this table at all.** They live in a separate, access-restricted file, `data/restricted/fairness_audit.csv`, used only by the fairness check (`src/qp/fairness_check.py`), joined back on `pseudo_id` — never as a model feature (`decisions.md` D3).
- **Support ticket free text is not used** anywhere in this pipeline (data minimisation, GDPR art. 5(1)(c)) — it contains phone numbers and birth dates and would need a separate assessment (`ai_act_risk_memo.md` §4).

## Uses

**Intended:** prioritising who gets a retention offer in a monthly Marketing campaign, always with a human (a marketer) validating before anything is sent (`docs/model_card.md`).

**Should not be used for:** anything listed as forbidden in `ai_act_risk_memo.md` §6 — refusing a sale or service, setting an individualised price, any fully automated decision, or any purpose outside retention marketing.

## Limits

- **~10 months of history** are available before the reference date for any single customer at most — a customer who signed up recently has a short behaviour window, which makes their features less reliable.
- **The unit is the account, not the person.** One individual can hold several ShopFast accounts (example: a customer named Camille has 2 accounts) — the model predicts per account, and a person active on one account but silent on another can still look "churned" on paper.
- **Imbalanced classes**: **12.3% of rows are `is_churned = 1`** (115 of 938). Evaluation must not rely on raw accuracy alone (see `docs/model_card.md`, Metrics).
- **No predictive signal**: the churn rate is flat (11–14%) across every feature, so no model trained on this table beats chance (`docs/model_card.md`, Metrics).
- **Objection to marketing (D2) is not in the data**: there is no objection flag in `customers.csv`, so objectors cannot be removed from this table yet. Customers without marketing consent (305 of 938) are kept, with `has_marketing_consent` as a feature. Open point for the DPO and the Owner.

## Reproducibility

Every build of this file is fingerprinted (SHA-256) in `data/manifests/training_set.json`, together with the hashes of the raw files, the dbt code and the export code (owned by the Custodian, Thierry). To rebuild and check it: set `SHOPFAST_PSEUDO_KEY` in `.env` (the pseudonyms, and therefore the hash, depend on it), then run `.un_all.ps1`; its step 3 (`src/custodian/verify_rebuild.py`) rebuilds the file and compares the hash bit for bit. A different fingerprint after rebuilding the same commit means the pipeline is not reproducible and blocks approval (`approval_workflow.md` §2, "Non-reproducible dataset").

## Maintenance

- **Owner:** Coline — approves any change of scope, the churn window, or the cutoff date.
- **Steward:** Wassim — keeps this datasheet, the model card, the glossary and the contract in sync with whatever the Custodian actually ships.
- **Custodian:** Thierry — rebuilds the dataset and re-runs the pipeline.
- **Triggers for a new version:** a new delivery of ShopFast's raw data, any change to `decisions.md` (D1–D8), or a drift check reaching **ALERT** (PSI ≥ 0.25 on any feature — `src/qp/drift_check.py`), which forces a rebuild and a full re-approval before the model is used again (`approval_workflow.md` §5).
