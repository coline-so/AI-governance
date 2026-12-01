# Risk memo — ShopFast churn model

**Author:** Owner & Lead · **Date:** 1 December 2026 · **Version:** 1.1 · **Status:** submitted for the Owner's decision (see `approval_workflow.md`)

> Analysis carried out by the project team from the EU AI Act (Regulation 2024/1689) and the GDPR. Thresholds and choices referred to as D1–D8 are recorded and justified in `decisions.md`.

## 1. The system

A logistic regression model estimates, for each ShopFast customer, the probability of not ordering again within the 12 months after a cut-off date (D1: T = 12/11/2025). The score is used only to prioritise marketing retention actions. It is read by the Marketing team, who then decide: no decision is taken automatically on the basis of the score.

**Known limits of the label.** The churn label is imbalanced (about 12.5% of customers are churned, about 127 examples) and rests on only about 10 months of history before the cut-off date. The score is therefore less precise than the figures of a balanced model suggest, and it is read as a ranking to prioritise actions, never as a certainty about one customer. These limits are stated in the model card (see D1). The 12-month window is longer than the 90th percentile of the gaps between two orders (278 days), so a normal pause is rarely mistaken for a departure.

## 2. Is it an AI system?

**Yes.** The Regulation defines an AI system as an automated system that, from the input it receives, infers outputs (predictions, recommendations, decisions) that can influence its environment (art. 3). Our model learns from historical data and produces a prediction for each customer: it falls within this definition.

## 3. What risk level?

The Regulation distinguishes four levels. We go through them one by one:

| Level | Question asked | Answer |
|---|---|---|
| Prohibited (art. 5) | Manipulation, exploitation of vulnerabilities, social scoring, etc.? | **No.** The score only sets the contact order of a commercial action, with no subliminal technique and no scoring of social behaviour. |
| High risk (art. 6, Annex III) | A listed use: credit, employment, insurance, education, access to essential services, etc.? | **No.** The score decides no credit, hiring, insurance or access to a service. It is used for marketing. |
| Transparency (art. 50) | Chatbot, generated content, emotion recognition? | **No.** The model does not interact with customers and generates no content. |
| Minimal risk | None of the above | **Yes.** No specific obligation arises from the Regulation. |

**Conclusion: minimal risk under the AI Act.** We nevertheless apply voluntary good practice: datasheet, model card, fairness audit, drift check.

**What would change this classification:** using the score to refuse a sale or service, to set an individualised price, or as a criterion for access to credit or insurance. Any change of purpose triggers a new approval (see `approval_workflow.md`, §5).

## 4. GDPR obligations (the real constraints)

- **Profiling.** The model evaluates customer behaviour from personal data: this is profiling (art. 4).
- **Pseudonymised data = personal data.** Replacing the identifier by a code (HMAC with a secret key, D8) reduces the risk but does not make the data anonymous (art. 4(5)). The GDPR applies to the training set and to the audit file.
- **Legal basis: legitimate interest** (art. 6(1)(f), D2). A three-step test must be documented: the interest pursued (retaining existing customers), necessity (the selected features are enough), and balancing against customers' rights (the reasonable expectations of a customer who buys regularly).
- **Right to object** (art. 21). For marketing, this right is absolute: a customer who objects is excluded from the training set and from targeting.
- **Article 22 not triggered.** It covers decisions based solely on automated processing that produce legal or similarly significant effects. Here a human decides the action and the effect is limited to a marketing message.
- **Impact assessment (DPIA, art. 35) needed.** Profiling customers across the whole base leads to one. The DPO carries it out or validates it before any real use. It is a deliverable to plan, not yet done at this stage.
- **Information and rights.** Customers must be informed of this profiling (arts. 13 and 14) and keep their rights of access and erasure (arts. 15 and 17). Minimisation (9 columns, with the audit attributes kept in a separate file, D3) and retention limited to 12 months (D7) reduce the exposure.
- **Free-text data is out of scope.** The support-ticket free text in ShopFast data contains phone numbers and birth dates. It is never used by the model; using it would require a separate assessment.

## 5. Remaining risks and who handles them

| Risk | Measure | Owned by |
|---|---|---|
| **Discrimination** (gap in targeting between age bands or between France and other countries) | Fairness audit on 4 age bands and FR / non-FR (D3). Owner thresholds: demographic parity ≤ 0.10, equalized odds ≤ 0.15 (D5), computed on out-of-fold predictions over the whole training set. A failure blocks approval; a group with fewer than 10 true churners is marked insufficient. | Quality & Privacy |
| **Wrong data** (cents incident: amounts in cents instead of euros; also duplicated customers, invalid ages and dates, negative amounts, orders of unknown customers) | Quality rule on the average basket (R05, critical), cleaning rules in the build step, and a data contract that fixes the unit (euros, 2 decimals) | Steward (rule, contract) and Custodian (execution) |
| **Weak label** (imbalanced class: about 12.5% churned; short history before T) | Limits stated in D1 and in the model card; metrics reported per class, not accuracy alone; human review of every action | Owner |
| **Drift of use** (reusing the score for another purpose) | Forbidden uses written in the model card, new approval at any change of purpose | Owner |
| **Re-identification** | HMAC with a secret key kept in `.env`, never in Git (D8), no direct identifier, k-anonymity k ≥ 5 on the audit export by grouping then removing the remaining rows (D4) | Quality & Privacy |
| **Data drift** | PSI per variable: warning from 0.10, block from 0.25 (D6) | Quality & Privacy |
| **Non-reproducible dataset** | Dataset fingerprint, manifest, fixed seed, run log | Custodian |

## 6. Forbidden uses of the score

- Refusing a sale, a service or a payment method.
- Setting an individualised price or discount with an unfavourable effect.
- Any automatic decision without human validation.
- Any use outside retention marketing, or combined with sensitive data.


