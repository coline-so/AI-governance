
  
  create view "shopfast"."main"."stg_customers__dbt_tmp" as (
    with raw_customers as (
    select distinct * from read_csv('../data/raw/customers.csv', header=true, all_varchar=true)
),
cleaned as (
    select
        cast(customer_id as integer) as customer_id,
        (upper(substr(trim(first_name), 1, 1)) || lower(substr(trim(first_name), 2))) as first_name,
        (upper(substr(trim(last_name), 1, 1)) || lower(substr(trim(last_name), 2))) as last_name,
        lower(trim(email)) as email,
        phone,
        coalesce(
            try_strptime(birth_date, '%Y-%m-%d'),
            try_strptime(birth_date, '%Y/%m/%d'),
            try_strptime(birth_date, '%d/%m/%Y'),
            try_strptime(birth_date, '%m-%d-%Y')
        )::date as birth_date,
        postal_code,
        city,
        case
            when upper(trim(country)) in ('FR','FRANCE','FRA') then 'FR'
            when upper(trim(country)) in ('DE','GERMANY','ALLEMAGNE','DEU') then 'DE'
            when upper(trim(country)) in ('ES','SPAIN','ESPAGNE') then 'ES'
            when upper(trim(country)) in ('BE','BELGIUM','BELGIQUE','BEL') then 'BE'
        end as country_code,
        coalesce(
            try_strptime(signup_date, '%Y-%m-%d'),
            try_strptime(signup_date, '%Y/%m/%d'),
            try_strptime(signup_date, '%d/%m/%Y'),
            try_strptime(signup_date, '%m-%d-%Y')
        )::date as signup_date,
        lower(trim(marketing_consent)) = 'true' as has_marketing_consent,
        replace(lower(trim(loyalty_tier)), 'platinium', 'platinum') as loyalty_tier,
        row_number() over (
            partition by lower(trim(email))
            order by signup_date asc, cast(customer_id as integer) asc
        ) as rn
    from raw_customers
)
select * exclude (rn)
from cleaned
where rn = 1
  );
