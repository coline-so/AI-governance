with params as (
    select cast('{{ var("ref_date", "2025-11-12") }}' as date) as ref_dt
),
eligible_customers as (
    select
        c.customer_id,
        c.loyalty_tier,
        c.has_marketing_consent,
        c.signup_date
    from {{ ref('dim_customers') }} c
    cross join params p
    where c.signup_date < p.ref_dt
),
past_orders as (
    select
        o.customer_id,
        o.order_id,
        o.order_date,
        o.net_revenue_eur
    from {{ ref('fct_orders') }} o
    cross join params p
    where o.order_date < p.ref_dt
      and o.status != 'cancelled'
),
past_features as (
    select
        ec.customer_id,
        ec.loyalty_tier,
        ec.has_marketing_consent,
        ec.signup_date,
        count(case when po.order_date >= (p.ref_dt - interval '365 days') then po.order_id end) as orders_last_12m,
        coalesce(sum(case when po.order_date >= (p.ref_dt - interval '365 days') then po.net_revenue_eur else 0 end), 0) as net_revenue_last_12m_eur,
        coalesce(round(avg(case when po.order_date >= (p.ref_dt - interval '365 days') then po.net_revenue_eur end), 2), 0) as avg_basket_last_12m_eur,
        coalesce(max(po.order_date), ec.signup_date) as last_order_before_ref
    from eligible_customers ec
    cross join params p
    left join past_orders po
        on ec.customer_id = po.customer_id
    group by
        ec.customer_id,
        ec.loyalty_tier,
        ec.has_marketing_consent,
        ec.signup_date,
        p.ref_dt
),
future_activity as (
    select
        o.customer_id,
        count(o.order_id) as orders_next_12m
    from {{ ref('fct_orders') }} o
    cross join params p
    where o.order_date >= p.ref_dt
      and o.order_date < (p.ref_dt + interval '365 days')
      and o.status != 'cancelled'
    group by o.customer_id
)
select
    f.customer_id,
    f.loyalty_tier,
    cast(f.has_marketing_consent as integer) as has_marketing_consent,
    f.orders_last_12m,
    round(f.net_revenue_last_12m_eur, 2) as net_revenue_last_12m_eur,
    f.avg_basket_last_12m_eur,
    datediff('day', f.last_order_before_ref, p.ref_dt) as recency_days,
    case
        when p.ref_dt >= date '2026-11-12' then null
        when coalesce(fa.orders_next_12m, 0) = 0 then 1
        else 0
    end as is_churned
from past_features f
cross join params p
left join future_activity fa
    on f.customer_id = fa.customer_id
where f.orders_last_12m >= 1
order by f.customer_id