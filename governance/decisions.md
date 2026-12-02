# Owner Decisions

The Owner sets the scope choices and the thresholds. The Steward puts them into words, the Custodian codes them, Quality & Privacy checks them. None of these choices is imposed by a text: they are deliberate, justified and dated decisions. To change one, open a Pull Request that changes the value **and** adds a dated line to the "Change history" section at the bottom of this file (see `approval_workflow.md`).

## Overview

| ID | Decision | Chosen value | Decided by | Date |
|----|----------|--------------|------------|------|
| D1 | Churn definition | No order within 12 months (365 days) after the cut-off date T = 12/11/2025 | Owner | 01/12/2026 |
| D2 | Legal basis | Legitimate interest, with right to object | Owner | 01/12/2026 |
| D3 | Audit attributes | 4 age bands and FR / non-FR, separate file, never used by the model | Owner | 01/12/2026 |
| D4 | Anonymity of the audit export | k ≥ 5, by grouping then removing the remaining rows | Owner | 01/12/2026 |
| D5 | Fairness thresholds | Demographic parity ≤ 0.10; equalized odds ≤ 0.15 | Owner | 01/12/2026 |
| D6 | Drift thresholds | PSI: warning at 0.10, block at 0.25 | Owner | 01/12/2026 |
| D7 | Retention | Dataset 12 months, model 24 months, logs 12 months | Owner | 01/12/2026 |
| D8 | Pseudonymisation key | Secret key in `.env`, never in Git, shared between members outside Git | Owner | 01/12/2026 |

The detailed justifications follow. Each one states what we decide, why, what we ruled out, the limit we accept, and how it is checked or revised.

---

## D1 — Churn definition

**Decision.** A customer is "churned" (`churn = 1`) if they placed at least one order up to the cut-off date T and none in the **12 months (365 days)** after T (`churn = 0` otherwise). The model's features are computed only from orders up to T; the label is computed only from after T. T = **12/11/2025** (`ref_date` in the dbt project), which is exactly one year before the end of the data (12/11/2026). This is the same definition as the group's glossary (`churned_customer`) and the dbt pipeline: one term, one definition.

**Why.**
- A customer has "left" only if they stay silent for longer than their normal buying rhythm. In the ShopFast data, 90% of the gaps between two orders of the same customer are shorter than 278 days. A 12-month window is longer than that, so a normal pause is almost never mistaken for a departure.
- Separating the computation of the features (before T) from the label (after T) prevents data leakage: the model must never "see" the future it is meant to predict.
- T + 365 days must fall before the end of the data. Otherwise a customer who has not reordered would be counted as lost when we simply do not yet know whether they will reorder: these would be false churns. Here T + 365 days = 12/11/2026, the last day of data.
- The definition matches the glossary and the dbt pipeline, so the whole project uses a single meaning of "churn".

**What the data says**
- Orders run from 01/01/2025 to 12/11/2026.
- Gap between two orders of the same customer: median 89 days, 75th percentile 169 days, **90th percentile 278 days**, 95th percentile 351 days.
- With T = 12/11/2025 and a 12-month window: **938** active customers in the built training set (at least one non-cancelled order in the 12 months before T), of which 12.3% are churned (**115** customers). The earlier estimate was about 1,018 and 127.
- For comparison, a 180-day window (T = 16/05/2026) would give 1,100 customers and 36% churn, but 180 days is below the 90th percentile of the gaps.

**Ruled out.**
- 60 to 270 days: all are below or close to the 90th percentile of the gaps (278 days). A normal pause is then often counted as a departure, so many "churned" customers are in fact still active (for 180 days: 36% churn, 1 normal gap in 10 longer than the window).
- 180 days: a more balanced class (36% churn) and more recent history, but a window shorter than the 90th percentile and a definition that would contradict the glossary and the dbt pipeline.

**Accepted limit.**
- The class is imbalanced: only 12.3% of customers are churned (115 examples). The model has fewer positive examples to learn from, and its metrics must be read with this in mind (accuracy alone is misleading).
- Only about 10 months of order history exist before T (from 01/01/2025), so the features describe a short past.
- The label is known only one year after T: the model predicts a departure that would be visible late. It is trained on a past period and then applied to the present, so drift (D6) must be watched.

---

## D2 — Legal basis: legitimate interest, with right to object

**Decision.** The processing relies on ShopFast's legitimate interest in retaining its existing customers (GDPR, art. 6(1)(f)). A customer who objects to marketing (art. 21) is excluded from the training set and from any targeting.

**Why.**
- The customers concerned have already bought from ShopFast and can reasonably expect retention actions.
- The test to document has three steps: the interest pursued (retention), necessity (the selected features are enough, with no sensitive data), and balancing against customers' rights (simple opposition, no automated decision).
- The right to object to marketing is absolute: this is the counterpart that makes legitimate interest acceptable.

**Ruled out.** Explicit consent as the only basis: it would greatly reduce the number of customers usable for training and could bias the dataset towards already-engaged customers.

**Accepted limit.** The choice of legal basis must be validated by the DPO, and the impact assessment (DPIA) is still to be done; the team is not made up of lawyers.

---

## D3 — Audit attributes: age band and country

**Decision.** The fairness audit uses two attributes: the **age band** (4 bands: 18–29, 30–44, 45–59, 60 and over) and the **country** (France versus outside France). Invalid ages go into "unknown" and are excluded from the fairness computation. These attributes are stored in a separate file and are **never** model features.

**Why.**
- Inequality between groups cannot be measured without knowing the group. We therefore keep the information for checking, but prevent the model from using it directly.
- The separation applies minimisation (GDPR, art. 5(1)(c)): only the checks access it, and the model does not need it to predict.
- These are the only "group" attributes available in the ShopFast data we handle (the customers table has no gender or other attribute of this kind).
- 10-year bands were ruled out: over the whole training set (about 1,018 customers), the 10–19 band has 31 people and only 3 churners, the 80–89 band 2 people, and the other bands only 14 to 23 churners each, too few for a reliable measure. Four wide bands give 201, 250, 239 and 281 customers, with 26, 32, 28 and 33 churners.
- The country is reduced to FR / non-FR: Germany, Belgium and Spain each hold only part of the 400 customers outside France, so keeping them apart splits the churners into groups that are too small. Grouped, they give 400 customers and 49 churners, against 588 customers and 74 churners for France.

---

## D4 — Anonymity of the audit export: k ≥ 5

**Decision.** In the audit file, each combination (age band, country, loyalty tier) must concern at least 5 customers (k ≥ 5). To get there, Quality & Privacy proceeds in this order: (1) group rare values (age band → "all", then country → "other"); (2) **remove from the audit file** the rows that remain in a combination of fewer than 5 customers. The number of rows removed is published in `reports/privacy_report.json`. The test `tests/test_privacy.py` checks that k ≥ 5 for 100% of the remaining rows.

**Why: the GDPR reason.**
- The audit file keeps age and country to measure fairness. Taken together with the loyalty tier, they form **quasi-identifiers**: none identifies a person alone, but their combination can. A combination that exists only once (k = 1) points to one specific customer. Someone who knows a Spanish customer over 60 who is a platinum member can find their row and read their result (predicted "churn" or not).
- The GDPR treats as personal any data relating to a person who can be identified indirectly, by cross-referencing (art. 4(1)). Pseudonymised data therefore remains personal (art. 4(5)): the audit file is subject to the GDPR.
- The principle of minimisation (art. 5(1)(c)) requires keeping only what is necessary, and security (art. 5(1)(f) and art. 32) requires reducing the risk of re-identification. k-anonymity is a simple, measurable safeguard that meets both: we keep the information useful for the audit (the trend per group) and remove the possibility of singling out a person.

**Why: the reason for the threshold of 5.**
- With k = 5, a person "hides" among at least 4 others: cross-referencing no longer points to an individual but to a group of at least 5, and the chance that a wrong lead is taken for the right one drops sharply. With k = 2 or 3, guessing remains easy.
- The course gives the rule of thumb: "never publish groups smaller than 5–10 people". We are within that range.
- We choose the **low end** of the range (5, not 10) because the file is internal: access is limited to the checks (Quality & Privacy, Owner), it is never used by the model, and it is kept for 12 months (D7). The risk is an internal leak, not a publication. The larger k is, the more rows are removed and the less data the fairness audit has for each group, which defeats its purpose.

**What the data says (about 1,018 customers in the churn population).**
- Before any grouping: 7% of rows (71) are in a combination of fewer than 5 customers, of which 10 are unique.
- After the two groupings: no row is unique, but 2 rows (0.2%) remain in a combination of 2 to 4 customers.
- These 2 rows are removed from the audit file: 0.2% of rows are lost to reach k ≥ 5 everywhere.

**Ruled out.**
- Settling for "no unique row": k = 2 offers little protection, because only two people share the profile.
- A third grouping step (also grouping the loyalty tier): it also reaches k ≥ 5, but it degrades the file's precision for every customer, whereas removal only touches 2 rows.
- k = 10: too many rows lost for an internal file, and a less reliable fairness audit per group.

---

## D5 — Fairness thresholds: parity ≤ 0.10 and equalized odds ≤ 0.15

**Decision.**
- Demographic parity: the gap between the targeting rate of the most-targeted group and that of the least-targeted group does not exceed 0.10 (10 points), for each audit attribute (age band and FR / non-FR, see D3).
- Equalized odds: the maximum gap in error rates between groups (churners missed, customers wrongly flagged) does not exceed 0.15.
- The gaps are computed on **out-of-fold predictions over the whole training set** (each customer is predicted by a model that did not see them during training), not on the test set alone. Performance metrics (such as ROC-AUC) can stay on the test set.
- A group with fewer than 10 true churners is marked "insufficient" and is not evaluated. A group of fewer than 30 people is flagged in the report, and its result is read with caution.
- A failure of this check blocks approval.

**Why: the reason for a fairness check.**
- The brief asks for proof that the data is "fair", and the success criterion says the model card must state the fairness results.
- The GDPR sets a principle of fairness of processing (art. 5(1)(a)): people must not be treated unjustly differently. The model targets customers for retention actions; if it targeted one age group or country much less, that group would receive fewer offers for no reason related to their behaviour.
- The risk memo classes the model as minimal risk (no fairness obligation in the AI Act at that level), but fairness remains good practice to document, and the DPO expects the proof.

**Why: the reason for the two measures.**
- Demographic parity compares the share of customers targeted in each group: if 40% of one group is targeted against 25% of another, the gap is 0.15. It is easy for a non-specialist to read.
- Equalized odds checks whether the model errs equally across groups. This measure is useful because one group may have more true churners: a difference in targeting is then not necessarily unfair. The two measures complement each other.

**Why: the reason for the thresholds.**
- There is no legal threshold. 0.10 and 0.15 are Owner choices, proportionate to the risk: the consequence for a customer is a marketing message, not a refusal of service or credit.
- Equalized odds is noisier than parity: it depends on the small number of true churners in each group. We therefore accept a wider threshold (0.15).
- The threshold must be achievable without hiding a real problem: since a failure blocks approval, a threshold that is too strict would produce failures that are only noise.

**What the data says.** On the built training set (938 customers, 115 churners; 931 after k-anonymity), with the groupings from D3: 18–29: 186 customers, 24 churners; 30–44: 221 and 28; 45–59: 225 and 26; 60 and over: 263 and 31; age generalised by k-anonymity (excluded): 36; France: 529 and 65; outside France: 366 and 44. Every compared group has at least 24 true churners, above the minimum of 10. On a 20% test set alone (about 188 customers), there would be only about 23 true churners, i.e. 5 to 6 per age band: every age band would be "insufficient" and the fairness result on age would be unknown, although the model card must state fairness results. This is why the gaps are computed out-of-fold on the whole set. With 10-year bands, the 10–19 and 80–89 bands (3 and 0 churners) would still be insufficient and the other bands would rest on 14 to 23 churners (see D3). Even with about 30 churners per group, the equalized-odds gaps remain noisy: they are read as an alert, not as a precise measure, and the model card states the number of churners per group.

**Ruled out.**
- 0.05: too strict with groups of about 30 churners, it would fail on simple random fluctuation.
- 0.20: wide enough to let through gaps we would consider troubling.
- 10-year bands and a per-country breakdown: groups too small (see D3).

---

## D6 — Drift thresholds: PSI at 0.10 (warning) and 0.25 (block)

**Decision.** The PSI compares the distribution of a variable in the training set and in a more recent set. Between 0.10 and 0.25: warning, we monitor. From 0.25: block, the model is re-examined before any use.

**Why.**
- These are the most widely used reading thresholds: below 0.10 the distribution is stable; above 0.25 the change is considered significant.
- A dataset that strays too far from the training set makes predictions unreliable, so the approval obtained no longer holds.

---

## D7 — Retention: dataset 12 months, model 24 months, logs 12 months

**Decision.**
- Training set and audit file: 12 months from generation, then deletion or re-pseudonymisation with a new key.
- Trained model: 24 months, then archiving of the model card and deletion of the model.
- Execution logs: 12 months (they contain no personal data).

**Why.**
- The storage limitation principle requires keeping personal data only as long as useful.
- Twelve months cover one retraining cycle (the dataset is rebuilt from the source tables with a new cut-off date), without keeping more.
- The model and its model card serve as proof of what was done: we keep them longer than the data.

**Accepted limit.** No single legal duration applies here: these durations are proportionate to the use and to be revisited if the use changes.

---

## D8 — Pseudonymisation key

**Decision.** The customer identifier is replaced by a code computed with HMAC-SHA256 and a secret key. The key is stored in a `.env` file that is never committed to Git (`.env` is listed in `.gitignore`) and is shared between the members who run the pipeline outside Git. There is no key in the repo, not even a demo key: without the key, `pseudonymise.py` stops with an error.

**Why.**
- A plain hash without a key can be broken by trying every possible identifier. With a secret key, the attacker cannot redo the computation.
- Keeping the key apart from the data prevents a single theft from allowing re-identification: the repo and the data files alone are not enough.
- Changing the key amounts to re-pseudonymising, which is used at the end of retention.

**Accepted limit.** Pseudonymised data remains personal data, because the key makes it possible to find the person (GDPR, art. 4(5)). The GDPR therefore applies to the training set. The key is only as safe as the way it is shared between members: it must never be sent through the repo, an issue or a pull request.

---

## Change history

| Date | Decision | Old value | New value | Reason | Author |
|---|---|---|---|---|---|
| 01/12/2026 | D1 to D8 | — | Initial values | Creation of the register | Owner |
| 01/12/2026 | D1 | 180 days, T = 16/05/2026 | 12 months, T = 12/11/2025 | Align with the glossary (`churned_customer`) and the dbt `ref_date`; 180 days is below the 90th percentile of the gaps (278 days) | Owner |
| 02/12/2026 | D1, D5 (figures only) | about 1,018 customers, 127 churners | 938 customers, 115 churners | Figures replaced by the actual build once the active-customer filter was enforced (Custodian). Decision values unchanged. The figures in D3 and D4 are the pre-build estimates that supported those decisions and are kept as such | Steward, pending Owner review |
| 01/12/2026 | D8 | Public demo key in the repo | Secret key in `.env`, never in Git | The key must stay apart from the data (art. 4(5)) | Owner |