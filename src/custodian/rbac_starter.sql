-- Contrôle d'accès RBAC & expiration à 90 jours pour le rôle data_science
CREATE SCHEMA IF NOT EXISTS governance;

CREATE OR REPLACE TABLE governance.access_grants (
    role_name VARCHAR PRIMARY KEY,
    granted_at TIMESTAMP NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    purpose VARCHAR NOT NULL
);

INSERT INTO governance.access_grants (role_name, granted_at, expires_at, purpose)
VALUES (
    'data_science',
    CURRENT_TIMESTAMP,
    CURRENT_TIMESTAMP + INTERVAL '90 days',
    'Entraînement et évaluation du modèle de prédiction du churn (DATA-482)'
);

CREATE OR REPLACE TABLE governance.ds_churn_training AS
SELECT * FROM read_csv_auto('data/processed/training_set.csv');

CREATE OR REPLACE VIEW governance.v_ds_churn_training AS
SELECT
    t.pseudo_id,
    t.country_code,
    t.loyalty_tier,
    t.has_marketing_consent,
    t.tenure_days,
    t.orders_count_before_ref,
    t.orders_last_12m,
    t.total_net_revenue_eur,
    t.avg_basket_eur,
    t.recency_days,
    t.is_churned
FROM governance.ds_churn_training t
INNER JOIN governance.access_grants g
    ON g.role_name = 'data_science'
   AND CURRENT_TIMESTAMP <= g.expires_at;