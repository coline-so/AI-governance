"""Governance thresholds, in one place (decisions.md D4-D6).

Changing a value here is a rule change: open a PR that also adds a dated
line to the "Change history" table of governance/decisions.md
(governance/approval_workflow.md, section 4).
"""

# D4 - k-anonymity of the fairness audit export
K_ANONYMITY = 5

# D5 - fairness thresholds (out-of-fold predictions, whole training set)
DEMOGRAPHIC_PARITY_MAX_GAP = 0.10
EQUALIZED_ODDS_MAX_GAP = 0.15
FAIRNESS_MIN_GROUP_SIZE = 30
FAIRNESS_MIN_POSITIVES = 10

# D6 - drift thresholds (PSI per feature)
PSI_WARN = 0.10
PSI_ALERT = 0.25
