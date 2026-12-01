# Approval workflow 

This document says who signs, in what order, what blocks automatically, who is accountable for each task, and how a rule is changed. Everything is written in the repo. The values of the thresholds are justified in `decisions.md` (D1–D8).

## 1. Who signs, in what order

The **Custodian** prepares (builds the dataset and runs the pipeline) but does not sign. Four signatures follow one another, each only if the previous one has been given:

| Order | Signatory | What they certify | Based on | Their signature is withheld if… |
|---|---|---|---|---|
| 1 | **Quality & Privacy** | The technical checks passed | `reports/` (quality, identifiers, fairness, drift), `tests/` | a check is red (see §2) |
| 2 | **Steward** | The data is classified and documented consistently | `classification_training_set.csv`, `datasheet.md`, `model_card.md`, glossary, dictionary, contract | a document is missing, out of date, or contradicts the reports |
| 3 | **DPO** | The processing complies with the GDPR | `ai_act_risk_memo.md` §4, DPIA, legal basis, opposition mechanism, retention | the opinion is unfavourable |
| 4 | **Owner** | Final decision: status of the model | 3 signatures above | one of the three previous signatories refuses |

**DPO (D9):** a third party outside the four project roles, because the team must not judge its own work. For the demo, the opinion is simulated.

**Final statuses (step 4):**
- *Approved*: everything is green; the model is used to prioritise marketing actions with human review.
- *Approved with conditions*: one point remains open, with an owner and a date in the record.
- *Refused*: a blocking check failed. The process restarts at the step concerned.

**How to sign:** each signatory adds their line to `governance/approval_record.md` (name, date, OK or KO, reason, dataset fingerprint, commit), in their own commit. The Git history proves the order and the author.

## 2. What blocks automatically

`python run_all.py` stops at the first failure (non-zero exit code), and the GitHub CI refuses the merge. No signature is possible while these points are red:

| Blocker | Trigger | Tool |
|---|---|---|
| A direct identifier found in the dataset | column or value of type email, phone, name, birth date | `tests/test_privacy.py` |
| Audit file below k ≥ 5 | a combination of age band, country and loyalty tier shared by fewer than 5 customers remains after grouping and removal (D4) | `tests/test_privacy.py` |
| Critical quality rule failing | duplicated or empty identifier, label outside 0 and 1, average basket outside the range (cents incident) | `src/qp/gx_suite.py` |
| Fairness failing | demographic parity > 0.10 or equalized odds > 0.15 on an attribute (D5) | `src/qp/fairness.py` |
| Strong drift | PSI ≥ 0.25 on a variable (D6) | `src/qp/drift.py` |
| Non-reproducible dataset | different fingerprint after rebuild | `tests/test_reproducibility.py` |
| Erased customer still present | an identifier from the exclusion list is in the dataset | `tests/test_erasure.py` |
| Breaking change to the contract | rename, removal or unit change of a column | `datacontract breaking` in CI |
| Invalid RACI | a row with zero or several `A` | `governance/check_raci.py` |

**Warnings (do not block, but must be read and explained in the model card):** PSI between 0.10 and 0.25; a group of fewer than 30 people in the fairness test set; the number of rows removed from the audit file.

What does not block by machine but by signature: an unfavourable DPO opinion, a missing model card, a change of purpose.

## 3. RACI

One `A` per row (R = responsible, A = accountable, C = consulted, I = informed). The source file is `governance/raci.csv`, checked by `check_raci.py`.

| Task | Owner (Lead) | Steward | Custodian | Quality & Privacy | DPO |
|---|---|---|---|---|---|
| Define scope, purpose and thresholds | A | C | I | C | C |
| Classify the columns | I | A/R | C | C | I |
| Build the dataset and the model | I | I | A/R | C | - |
| Run the automatic checks | I | I | C | A/R | - |
| Pseudonymise and check identifiers | I | C | C | A/R | C |
| Write datasheet and model card | C | A/R | C | C | I |
| GDPR compliance opinion and DPIA | I | C | I | C | A/R |
| Final approval decision | A/R | C | I | C | C |
| Change a rule or a threshold | A | R | C | C | C |
| Change the data contract | A | R | C | I | I |
| Grant data-science access | A | C | R | I | C |
| Retrain after a drift alert | A | I | R | R | - |
| Erase a customer (right to erasure) | I | C | R | C | A |

## 4. Where it is written and how a rule is changed

**Where:** everything is in the repo.
- Decisions and thresholds: `governance/decisions.md` and `src/config.py`
- Quality rules: `governance/quality_rules.csv` and `src/qp/gx_suite.py`
- Data contract: `governance/contracts/`
- RACI and workflow: `governance/approval_workflow.md`
- Signatures: `governance/approval_record.md`

**How a rule is changed:**
1. Create a branch (`git checkout -b role/topic`); never change `main` directly.
2. Change the rule and its written trace (for example the threshold in `config.py` and the dated line in `decisions.md`).
3. Open a Pull Request that explains the change and its reason.
4. GitHub automatically requests a review from the folder's owner, defined in `CODEOWNERS`. The merge is possible only with their approval and a green CI.
5. After the merge, the rule changes and its history stays viewable (`git log`). If the rule touches scope or purpose, approval resumes at the matching step in §5.


## 5. When to redo the approval

| Event | Resume at signature |
|---|---|
| Change of purpose | 3 (DPO), then 4 |
| Variable added or removed | 1, then all following |
| Change of the churn window or cut-off date (D1) | 1, then all following |
| Change of the audit attributes or bands (D3) | 1, then all following |
| Change to the data contract | 2, then following |
| Drift alert (PSI ≥ 0.25) | 1, then following |
| Erasure of a customer, after rebuild | 1, then following |
| 90 days after approval | 4 (access and log review by the Owner and Quality & Privacy) |
