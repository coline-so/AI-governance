# Model card — ShopFast churn model

Following the *Model Cards for Model Reporting* format (Mitchell et al.). Author: Wassim (Steward) · Date: 2026-12-01 · Status: skeleton — fixed sections filled now; metrics sections filled after the first training run (Custodian) and the fairness/drift checks (Quality & Privacy).

## Model details

- **Model type:** logistic regression (`scikit-learn`), binary classifier.
- **Version:** v0.1 (no trained model committed yet — this card is being written ahead of the first run, per the project's checkpoint process).
- **Date:** 2026-12-01.
- **Owner:** Coline (Owner & Lead) — approves the model for use (`governance/approval_workflow.md`).
- **Steward:** Wassim (Steward) — owns this card, the datasheet, the glossary and the data contract.
- **Trained on:** `data/processed/training_set.csv`, described in `docs/datasheet.md`.

## Intended use

Score each in-scope ShopFast customer account with a probability of churning (see `churned` in the glossary and `decisions.md` D1). The score is used **only** to prioritise the contact order of **monthly loyalty / retention campaigns** run by the Marketing team. Every send is reviewed and validated by a marketer before it goes out: the model never contacts a customer on its own.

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

## Metrics — **TBD (pending training run)**

To be filled once `src/train.py` has produced a model and `reports/` holds real output:

- Classification metrics on a held-out test set (precision, recall, ROC-AUC) — accuracy alone is not meaningful given the ~12.5% positive rate (`docs/datasheet.md`, Limits).
- **Fairness** (`src/qp/fairness_check.py`): demographic parity gap and equalized odds gap per audited attribute, against the Owner's thresholds (`decisions.md` D5: parity ≤ 0.10, equalized odds ≤ 0.15). A group under 30 people is flagged, not hidden.
- **Drift** (`src/qp/drift_check.py`): PSI per feature against the most recent scoring set (`decisions.md` D6: warning ≥ 0.10, block ≥ 0.25).

## Evaluation data

A held-out split of `training_set.csv`, same population and cutoff rules as the training data (`docs/datasheet.md`). **TBD**: exact split method and size, set by the Custodian when `src/train.py` is built.

## Training data

See `docs/datasheet.md` for the full description, collection process, cleaning steps and personal-data handling. Summary: ShopFast customers + orders, January 2025 → November 2026, 7 behaviour features + 1 pseudonymised id, label computed with a 12-month (365-day) post-cutoff window (`decisions.md` D1) — the same window as the glossary's `churned_customer`.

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
