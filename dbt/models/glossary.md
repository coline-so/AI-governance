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
Formula: `lifetime_orders >= 1 AND last_order_date < CURRENT_DATE - INTERVAL '12 months'` · Example: customer whose last completed order was 14 months ago → churned.
Owner: Sara Martin (Head of Sales) · Steward: Karim Benali · Status: approved (2026-11-25)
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