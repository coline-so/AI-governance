# Approval workflow 

This document says who signs, in what order, what blocks automatically, who is accountable for each task, and how a rule is changed. Everything is written in the repo. The values of the thresholds are justified in `decisions.md` (D1–D8).

## 1. Who signs, in what order

The **Custodian** prepares (builds the dataset and runs the pipeline) but does not sign. Four signatures follow one another, each only if the previous one has been given:

| Order | Signatory | What they certify | Based on | Their signature is withheld if… |
|---|---|---|---|---|
| 1 | **Quality & Privacy** | The technical checks passed | `reports/` (quality, identifiers, fairness, drift), `tests/` | a check is red (see §2) |
| 2 | **Steward** | The data is classified and documented consistently | column classifications in `governance/contracts/training_set.yml` and `dbt/models/**/_*.yml`, `datasheet.md`, `model_card.md`, glossary, dictionary (`dbt/export_dictionary.py`), contracts | a document is missing, out of date, or contradicts the reports |
| 3 | **DPO** | The processing complies with the GDPR | `ai_act_risk_memo.md` §4, DPIA, legal basis, opposition mechanism, retention | the opinion is unfavourable |
| 4 | **Owner** | Final decision: status of the model | 3 signatures above | one of the three previous signatories refuses |


**Final statuses (step 4):**
- *Approved*: everything is green; the model is used to prioritise marketing actions with human review.
- *Approved with conditions*: one point remains open, with an owner and a date in the record.
- *Refused*: a blocking check failed. The process restarts at the step concerned.

**How to sign:** each signatory adds their line to `governance/approval_record.md` (name, date, OK or KO, reason, dataset fingerprint, commit), in their own commit. The Git history proves the order and the author.

## 2. What blocks automatically

`.un_all.ps1` (locally, and the GitHub CI on every pull request) runs two kinds of checks.

**Technical checks** stop the run at the first failure (non-zero exit code) and the CI refuses the merge:

| Blocker | Trigger | Tool |
|---|---|---|
| dbt model or schema test failing | duplicate or empty key, unexpected status, tier or country | `dbt build` |
| Undocumented model | a dbt model without description or `meta.owner`, or a PII column without classification | `dbt/check_governance.py` |
| Non-reproducible dataset | different fingerprint after rebuild | `src/custodian/verify_rebuild.py` |
| A control does not work | the PII gate, pseudonymisation, k-anonymity, fairness, drift or RACI check misjudges known good or bad data; the 90-day access grant does not expire | `tests/` (pytest) |
| Critical quality rule failing | duplicated or empty identifier, label outside 0 and 1, average basket outside the range (cents incident), inactive customer in scope | `governance/churn_contract.yaml` (`datacontract test`) |
| A direct identifier found in the dataset | column or value of type email, phone, IBAN, name, birth date, raw `customer_id` | `src/qp/pii_check.py` |
| Audit file below k ≥ 5 | a combination of age band, country and loyalty tier shared by fewer than 5 customers remains after grouping and removal (D4) | `src/qp/fairness_audit.py` |
| Invalid RACI | a row with zero or several `A` | `governance/check_raci.py` |

**Governance gates** always run to the end and produce a verdict, `reports/governance_verdict.json`: **GO** or **NO-GO**. A NO-GO is a valid result, not a crash: Quality & Privacy cannot sign step 1, so no approval is possible. `.un_all.ps1 -Strict` turns a NO-GO into a failed run (for a release job).

| Gate | Trigger for NO-GO | Tool |
|---|---|---|
| Fairness failing | demographic parity > 0.10 or equalized odds > 0.15 on an attribute (D5) | `src/qp/fairness_check.py` |
| Strong drift | PSI ≥ 0.25 on a variable (D6) | `src/qp/drift_check.py` |

**Not automated yet:** erasure of a customer (no exclusion list exists in the data; done by hand with a rebuild, see §5) and breaking-change detection on the contract (`datacontract breaking` is not wired into the CI; a column change is caught by `datacontract test` failing).

**Warnings (do not block, but must be read and explained in the model card):** PSI between 0.10 and 0.25; a group of fewer than 30 people in the fairness evaluation set (a group with fewer than 10 true churners is marked insufficient); the number of rows removed from the audit file.

What does not block by machine but by signature: an unfavourable DPO opinion, a missing model card, a change of purpose.

## 3. RACI

One `A` per row (R = responsible, A = accountable, C = consulted, I = informed). The source file is `governance/raci.csv`, checked by `governance/check_raci.py` on every run.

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
- Quality rules: `governance/churn_contract.yaml` (executable, ODCS v3.0.2) and the dbt tests in `dbt/models/**/_*.yml`
- Data contract: `governance/contracts/`
- RACI and workflow: `governance/approval_workflow.md`, `governance/raci.csv` (checked by `governance/check_raci.py`)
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
