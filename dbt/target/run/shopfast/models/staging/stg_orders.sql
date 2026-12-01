
  
  create view "shopfast"."main"."stg_orders__dbt_tmp" as (
    -- One row per valid order.
-- Cleans 4 date formats, normalizes status, removes duplicates, null/2027 dates, and orphan orders.
with src as (
    select
        cast(order_id as integer) as order_id,
        cast(customer_id as integer) as customer_id,
        coalesce(
            try_strptime(trim(order_date), '%Y-%m-%d'),
            try_strptime(trim(order_date), '%Y/%m/%d'),
            try_strptime(trim(order_date), '%d/%m/%Y'),
            try_strptime(trim(order_date), '%m-%d-%Y')
        )::date as parsed_order_date,
        case lower(trim(status))
            when 'canceled' then 'cancelled'
            else lower(trim(status))
        end as status,
        lower(trim(channel)) as channel,
        upper(trim(shipping_country)) as shipping_country,
        cast(total_amount_eur as decimal(10,2)) as total_amount_eur
    from read_csv('../data/raw/orders.csv', header=true, all_varchar=true)
),
deduped as (
    select
        *,
        row_number() over (partition by order_id order by parsed_order_date asc) as rn
    from src
    where parsed_order_date is not null                 -- élimine les 11 commandes sans date
      and parsed_order_date <= date '2026-11-12'        -- élimine les 5 commandes datées de 2027
)
select
    d.order_id,
    d.customer_id,
    d.parsed_order_date as order_date,
    d.status,
    d.channel,
    d.shipping_country,
    d.total_amount_eur
from deduped d
inner join "shopfast"."main"."stg_customers" c
    on d.customer_id = c.customer_id                    -- élimine les 14 commandes de clients inconnus
where d.rn = 1
  );
