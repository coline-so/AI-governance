CREATE SCHEMA IF NOT EXISTS gov;

CREATE OR REPLACE TABLE gov.access_grants (
    role_name VARCHAR,
    dataset_name VARCHAR,
    granted_at DATE,
    expires_at DATE
);

INSERT INTO gov.access_grants VALUES
    ('role_data_science', 'v_ds_churn_training', CURRENT_DATE, CURRENT_DATE + INTERVAL '90 days'),
    ('role_ml_ops', 'v_ds_churn_scoring', CURRENT_DATE, CURRENT_DATE + INTERVAL '90 days');

CREATE OR REPLACE VIEW gov.v_ds_churn_training AS
SELECT
    t.pseudo_id,
    t.loyalty_tier,
    t.has_marketing_consent,
    t.tenure_days,
    t.orders_count_before_ref,
    t.orders_last_12m,
    t.total_net_revenue_eur,
    t.avg_basket_eur,
    t.recency_days,
    t.is_churned
FROM read_csv_auto('data/processed/training_set.csv') t
WHERE EXISTS (
    SELECT 1
    FROM gov.access_grants g
    WHERE g.role_name = 'role_data_science'
      AND g.dataset_name = 'v_ds_churn_training'
      AND CURRENT_DATE <= g.expires_at
);