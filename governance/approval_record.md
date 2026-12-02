# Approval record

Each signatory adds **one line, in their own commit**, in the order of `approval_workflow.md` §1: Quality & Privacy → Steward → DPO → Owner. The Git history proves the order and the author. A signature is only valid for the dataset fingerprint and commit it names.

Current state of the gates for the latest build: see `reports/governance_verdict.json`. A **NO-GO** verdict means Quality & Privacy cannot sign step 1.

| Step | Signatory | Name | Date | OK / KO | Reason | Dataset fingerprint | Commit |
|---|---|---|---|---|---|---|---|
| 1 | Quality & Privacy | Djamel Nafisse | 2026-12-02 | KO | D5 fairness: equalized odds gap on age_band = 0.179 > 0.15 (`reports/fairness_report.json`). PII gate PASS, k-anonymity k ≥ 5 PASS (7 rows removed), drift OK (max PSI 0.059). | `db50ba628d5ac74fb0bc1b4782fb084564c9a587418ddc06048794be4631f793` | `8c6a4d5` |
