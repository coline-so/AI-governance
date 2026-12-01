# Model card — ShopFast churn model

Following the *Model Cards for Model Reporting* format (Mitchell et al.). Author: Wassim (Steward) · Date: 2026-12-01 · Status: skeleton — fixed sections filled now; metrics sections filled after the first training run (Custodian) and the fairness/drift checks (Quality & Privacy).

## Model details

- **Model type:** logistic regression (`scikit-learn`), binary classifier.
- **Version:** v1.0 — first real training run, Custodian, commit `750a2da`, dataset fingerprint `93a2c101...` (`reports/metrics.json`, `data/manifests/training_set.json`), random seed 42.
- **Date:** 2026-12-01.
- **Owner:** Coline (Owner & Lead) — approves the model for use (`governance/approval_workflow.md`).
- **Steward:** Wassim (Steward) — owns this card, the datasheet, the glossary and the data contract.
- **Trained on:** `data/processed/training_set.csv`, described in `docs/datasheet.md`.

## Intended use

Score each in-scope ShopFast customer account with a probability of churning (see `churned_customer` in the glossary, column `is_churned` in the built table, and `decisions.md` D1). The score is used **only** to prioritise the contact order of **monthly loyalty / retention campaigns** run by the Marketing team. Every send is reviewed and validated by a marketer before it goes out: the model never contacts a customer on its own.

## Forbidden uses

Reused directly from the Owner's risk memo (`governance/ai_act_risk_memo.md` §6), not reinterpreted here:

- Refusing a sale, a service, or a payment method.
- Setting an individualised price or discount with an unfavourable effect.
- Closing or restricting a customer account on the basis of the score.
- Using the score as a factor in credit or any similar financial decision.
- Contacting a customer who has not given marketing consent, or who objected (GDPR art. 21) — these customers are excluded from the training set itself (`docs/datasheet.md`), not just from targeting.
- Any fully automated decision made without a human reviewing it first.
- Any use outside retention marketing, or combined with sensitive/protected data.

## Factors

Audited groups (never used as model features — `decisions.md` D3): **age band** (18–29, 30–44, 45–59, 60+) and **country** (France / outside France). Kept in a separate access-restricted file (`data/restricted/fairness_audit.csv`) and joined only for the fairness check.

## Metrics

**Classification (`reports/metrics.json`, first real run, 1,132 rows, seed 42):**

| Metric | Value |
|---|---|
| Accuracy | 0.513 |
| F1 score | 0.193 |
| ROC-AUC | 0.463 |
| Rows predicted churned | 529 / 1,132 (47%) |

**Reading these numbers (do not hide the problem):** ROC-AUC of 0.463 is **below 0.5** — on this run, the model ranks customers no better than chance, and slightly worse. The model predicts 47% of customers as churned, far above the ~12.5% actual churn rate recorded in `docs/datasheet.md` and `decisions.md` D1: it is drastically over-predicting churn. Accuracy (0.513) is not informative here given the class imbalance — it is barely above what a model predicting a single constant class would score by chance on a near-balanced error split, and far below what a model that learned the imbalance should reach (~87.5%, i.e. always predicting "not churned"). **These results do not currently clear the Owner go/no-go gate** (`approval_workflow.md` §1, step 4): the Steward's signature on this card should be read as "the reporting is honest and complete", not as "the model is fit for use". The Custodian and Owner need to decide whether this is a training bug (e.g. the model trained to predict the wrong target, or on unscaled/leaky features) or a genuine first-pass baseline to iterate on — out of scope for the Steward to diagnose further.

**Fairness** (`src/qp/fairness_check.py`): demographic parity gap and equalized odds gap per audited attribute, against the Owner's thresholds (`decisions.md` D5: parity ≤ 0.10, equalized odds ≤ 0.15), computed out-of-fold over the whole training set. A group with fewer than 10 true churners is marked insufficient; a group under 30 people is flagged, not hidden. **Not yet run / no report committed** (`reports/` holds only `metrics.json`) — Quality & Privacy.

**Drift** (`src/qp/drift_check.py`): PSI per feature against the most recent scoring set (`decisions.md` D6: warning ≥ 0.10, block ≥ 0.25). **Not yet run / no report committed** — Quality & Privacy.

## Evaluation data

The metrics above are computed on `data/processed/training_set.csv` (1,132 rows) itself, built with `ref_date = 2025-11-12` (`src/custodian/train.py`, `reports/metrics.json`). A separate `scoring_set.csv` exists (`ref_date = 2026-11-12`, label `is_churned` null by construction) for applying the model, not for evaluating it. **Open question for the Custodian**: whether the reported metrics come from a genuine held-out split or from scoring the training rows themselves — the latter would overstate performance, which would make the already-poor ROC-AUC (0.463) even more concerning.

## Training data

See `docs/datasheet.md` for the full description, collection process, cleaning steps and personal-data handling. Summary: ShopFast customers + orders, January 2025 → November 2026, 8 behaviour features (`tenure_days`, `orders_count_before_ref`, `orders_last_12m`, `total_net_revenue_eur`, `avg_basket_eur`, `recency_days`, `loyalty_tier`, `has_marketing_consent`) + 1 pseudonymised id, label `is_churned` computed with a 12-month (365-day) post-cutoff window (`decisions.md` D1) — the same window as the glossary's `churned_customer`.

## Limits

Same limits as the training data (`docs/datasheet.md`, Limits), because the model can only be as reliable as what it was trained on:

- ~10 months of history at most per customer before the reference date.
- Predicts per **account**, not per person (one person can hold several accounts).
- Imbalanced classes (~12.5% churned) — read any single metric with that in mind.
- The 12-month churn window is **above** the 90th percentile of real reorder gaps (278 days, `decisions.md` D1), so a normal pause is rarely mistaken for a departure — but the label is only known a full year after the cutoff, meaning the model predicts a departure that becomes visible late and is applied to a more recent period than it was trained on (watch drift, D6).

## Ethical considerations

Classified **minimal risk** under the EU AI Act (`ai_act_risk_memo.md` §3) and as **profiling** under GDPR (§4): legal basis is legitimate interest with an absolute right to object, pseudonymisation is not anonymisation, and a Data Protection Impact Assessment is required before any real-world use (not yet done at this stage). Re-identification risk on the fairness-audit export is controlled by k-anonymity, k ≥ 5 (`decisions.md` D4).

## Caveats and recommendations

- Do not promote this model to production use before all four signatures in `governance/approval_workflow.md` §1 are recorded (Quality & Privacy → Steward → DPO → Owner).
- Re-run fairness and drift checks, and re-sign approval, on any drift ALERT, any change to `decisions.md`, or any change of purpose (`approval_workflow.md` §5).
- Treat every number in the Metrics section above as a placeholder until the first real training run lands.
