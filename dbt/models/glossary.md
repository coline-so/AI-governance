{% docs gross_revenue %}
**Gross revenue (EUR)** — total amount paid by the customer for an order, VAT included, shipping included, before refunds.
Owner: Head of Sales · Steward: Karim Benali · Status: approved (2026-11-10)
{% enddocs %}

{% docs net_revenue %}
**Net revenue (EUR)** — gross order revenue minus refunds, excluding VAT (20%), with shipping fees included.
Formula: `ROUND((gross_revenue_eur - refunded_eur) / 1.20, 2)` · Example: €120 paid, €0 refunded → €100.00 net revenue.
Owner: Paul Girard (Head of Finance) · Steward: Karim Benali · Status: approved (2026-11-25)
{% enddocs %}

{% docs active_customer %}
**Active customer** — customer account with at least one non-cancelled order (`status != 'cancelled'`) in the last 12 months. (Note: Sales uses a separate operational term `recently_active_customer_6m` for its 6-month seasonal campaigns).
Formula: `last_order_date >= CURRENT_DATE - INTERVAL '12 months'` (on non-cancelled orders) · Example: customer with a delivered order 4 months ago → active.
Owner: Paul Girard (Head of Finance) · Steward: Karim Benali · Status: approved (2026-11-25)
{% enddocs %}

{% docs churned_customer %}
**Churned customer** — previously active customer account with no non-cancelled order in the last 12 months.
Formula: `lifetime_orders >= 1 AND last_order_date < CURRENT_DATE - INTERVAL '12 months'`

**Model use (frozen, reproducible).** `CURRENT_DATE` is not reproducible: it changes every day, so the same query run twice gives two different populations. For the churn model, "today" is frozen at the reference date **2026-11-12** (the last date covered by the data). The rolling 12-month window this freezes to is **2025-11-13 → 2026-11-12**: a customer with at least one non-cancelled order inside that window is `active` (`churned = 0`); a customer with prior orders but none inside that window is `churned = 1`.
- Example `churned = 0`: `lifetime_orders = 6`, last completed order on **2026-06-01** (inside the window) → active.
- Example `churned = 1`: `lifetime_orders = 3`, last completed order on **2025-09-10** (before 2025-11-13, outside the window) → churned.

Owner: Coline (Owner & Lead) · Steward: Wassim (Steward) · Status: approved (2026-12-01)
{% enddocs %}

{% docs pseudonymisation %}
**Pseudonymisation** — replacing a direct identifier (here `customer_id`) by a code computed with a keyed function (HMAC-SHA256 + secret key), so the original value cannot be recovered without the key. Pseudonymised data is **not** anonymous: holding the key (or re-running the same key against a guessed value) re-identifies the person, so GDPR still applies to it in full.
Formula: `pseudo_id = HMAC_SHA256(key, str(customer_id))[:16]` (`src/qp/pseudonymise.py`) · Example: `customer_id = 10423` → `pseudo_id = "a1e4f9c2b7d08e3f"` (illustrative; real value depends on the secret key).
Owner: Coline (Owner & Lead) · Steward: Wassim (Steward) · Status: approved (2026-12-01)
{% enddocs %}

{% docs dataset_version %}
**Dataset version** — the exact, frozen content of a processed dataset (e.g. the churn training set), identified by the SHA-256 fingerprint of its file plus a manifest recording the row count, the build commit and the build date. Two runs that produce the same fingerprint are the same dataset; a different fingerprint after a rebuild means something changed upstream (data, code or a decision in `decisions.md`) and the model may need to be re-approved.
Formula: `version_id = sha256(training_set.csv)` · Example: `training_set.csv` built on 2026-12-01 from commit `b3cd679` → fingerprint `7e2a...9f0c`, recorded in `data/processed/manifest.json`.
Owner: Coline (Owner & Lead) · Steward: Wassim (Steward) · Status: approved (2026-12-01)
{% enddocs %}

{% docs fairness_metric %}
**Fairness metric** — a measure comparing the model's behaviour across groups defined by an audit attribute (age band, country — see `decisions.md` D3), never by a feature the model actually uses. This project reports two: **demographic parity gap** (difference in the share of each group predicted `churned`) and **equalized odds gap** (largest difference in true-positive or false-positive rate between groups). A group below 30 people is flagged and read with caution; a check above its threshold (parity > 0.10, equalized odds > 0.15 — D5) blocks approval.
Formula: `gap = max(|TPR_group_a - TPR_group_b|, |FPR_group_a - FPR_group_b|)` (`src/qp/fairness_check.py`) · Example: TPR = 0.62 for France vs 0.71 for outside France → gap = 0.09, below the 0.15 threshold → pass.
Owner: Coline (Owner & Lead) · Steward: Wassim (Steward) · Status: approved (2026-12-01)
{% enddocs %}

{% docs order %}
**Order** — commercial purchase transaction placed by a customer account on a sales channel (`web`, `mobile_app`, `marketplace`), uniquely identified by `order_id`.
Formula: 1 row per unique `order_id` in `stg_orders` · Example: order #1042 placed on `web` for €120.00 gross.
Owner: Sara Martin (Head of Sales) · Steward: Karim Benali · Status: approved (2026-11-25)
{% enddocs %}

{% docs customer %}
**Customer** — registered ShopFast user account identified by `customer_id` (note: one individual person may hold multiple accounts).
Formula: 1 row per unique `customer_id` in `stg_customers` · Example: account registered in FR with loyalty tier `gold`.
Owner: Sara Martin (Head of Sales) · Steward: Karim Benali · Status: approved (2026-11-25)
{% enddocs %}