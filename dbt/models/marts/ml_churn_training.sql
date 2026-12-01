{% set ref_date = var('ref_date') %}

with params as (
    select
        cast('{{ ref_date }}' as date) as ref_dt,
        cast('{{ ref_date }}' as date) - interval '12 months' as past_12m_dt,
        cast('{{ ref_date }}' as date) + interval '12 months' as future_12m_dt
),

valid_orders as (
    select
        o.order_id,
        o.customer_id,
        o.order_date,
        o.net_revenue_eur
    from {{ ref('fct_orders') }} o
    where o.status != 'cancelled'
),

past_features as (
    select
        c.customer_id,
        c.country_code,
        c.loyalty_tier,
        c.has_marketing_consent,
        c.signup_date,
        count(o.order_id) as orders_count_before_ref,
        count(case when o.order_date >= p.past_12m_dt then o.order_id end) as orders_last_12m,
        coalesce(sum(o.net_revenue_eur), 0) as total_net_revenue_eur,
        coalesce(round(avg(o.net_revenue_eur), 2), 0) as avg_basket_eur,
        max(o.order_date) as last_order_before_ref
    from {{ ref('dim_customers') }} c
    cross join params p
    left join valid_orders o
        on c.customer_id = o.customer_id
        and o.order_date < p.ref_dt
    where c.signup_date < p.ref_dt
    group by
        c.customer_id,
        c.country_code,
        c.loyalty_tier,
        c.has_marketing_consent,
        c.signup_date
),

future_activity as (
    select
        o.customer_id,
        count(o.order_id) as orders_next_12m
    from valid_orders o
    cross join params p
    where o.order_date >= p.ref_dt
      and o.order_date < p.future_12m_dt
    group by 1
)

select
    f.customer_id,
    f.country_code,
    f.loyalty_tier,
    cast(f.has_marketing_consent as integer) as has_marketing_consent,
    datediff('day', f.signup_date, p.ref_dt) as tenure_days,
    f.orders_count_before_ref,
    f.orders_last_12m,
    round(f.total_net_revenue_eur, 2) as total_net_revenue_eur,
    f.avg_basket_eur,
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