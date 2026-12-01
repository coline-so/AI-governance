# Datasheet — ShopFast churn training set

Following the *Datasheets for Datasets* format (Gebru et al.). Author: Wassim (Steward) · Date: 2026-12-01 · Status: text approved, figures pending the first real build by the Custodian (marked **TBD** below).

Schema reference: `governance/contracts/training_set.yml` (draft, pending Custodian sign-off). Terms in `code` are defined in `dbt/models/glossary.md`.

## Motivation

This dataset exists to **predict customer churn** so ShopFast's Marketing team can send loyalty / retention offers to the customers most likely to leave — before they actually do. It is not used for pricing, credit, access to a service, or any automated decision without human review (see `governance/ai_act_risk_memo.md`, §6, "Forbidden uses").

## Composition

One row = one customer account that is an `active_customer` (see glossary) as of the frozen reference date **2025-11-12**. Each row holds:

- 8 behaviour features computed strictly **before** the cutoff date: `tenure_days`, `orders_count_before_ref`, `orders_last_12m`, `total_net_revenue_eur`, `avg_basket_eur`, `recency_days`, `loyalty_tier`, `has_marketing_consent` — see `training_set.yml` for the exact list and types (`primary_channel`, proposed in an earlier draft, was never built);
- 1 pseudonymised join key (`pseudo_id`);
- 1 label, `is_churned` (`0`/`1`), computed **after** the cutoff, following the model's 12-month (365-day) window (`decisions.md` D1) — now the **same** definition as the glossary's `churned_customer` (no more distinct generic vs. model-specific window: one term, one definition across the project).

Row count: **1,132** customer accounts (first real build, Custodian, commit `750a2da`, `reports/metrics.json`). Close to the ~1,018–1,100 estimates in `decisions.md` D1 — the small difference comes from the final eligibility rule (`signup_date < cutoff`), not from a change of window.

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
- **cancelled orders** (`status = 'cancelled'`), excluded from every revenue and "last order" computation, so a cancelled order never makes a customer look more active than they are.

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
- **Imbalanced classes**: roughly **12.5% of rows are `churned = 1`**. Evaluation must not rely on raw accuracy alone (see `docs/model_card.md`, Metrics).

## Reproducibility

Every build of this file is fingerprinted (SHA-256) and logged in a manifest (dataset hash, row count, build commit, build date — owned by the Custodian, Thierry). To rebuild the exact same file: check out the commit recorded in the manifest, then run the Custodian's build command (`dbt build` + the training-set export script). A different fingerprint after rebuilding the same commit means the pipeline is not reproducible and blocks approval (`approval_workflow.md` §2, "Non-reproducible dataset").

## Maintenance

- **Owner:** Coline — approves any change of scope, the churn window, or the cutoff date.
- **Steward:** Wassim — keeps this datasheet, the model card, the glossary and the contract in sync with whatever the Custodian actually ships.
- **Custodian:** Thierry — rebuilds the dataset and re-runs the pipeline.
- **Triggers for a new version:** a new delivery of ShopFast's raw data, any change to `decisions.md` (D1–D8), or a drift check reaching **ALERT** (PSI ≥ 0.25 on any feature — `src/qp/drift_check.py`), which forces a rebuild and a full re-approval before the model is used again (`approval_workflow.md` §5).
