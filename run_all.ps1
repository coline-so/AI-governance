param(
    # Fail the run (exit 1) when the governance verdict is NO-GO. Use for a release job.
    [switch]$Strict
)
$ErrorActionPreference = "Stop"

function Invoke-Step([string]$title, [scriptblock]$cmd) {
    Write-Host "`n== $title" -ForegroundColor Cyan
    & $cmd
    if ($LASTEXITCODE -ne 0) {
        Write-Host "ÉCHEC : $title (code $LASTEXITCODE). Pipeline arrêté." -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

# --- Contrôles techniques : chacun doit passer, sinon le pipeline s'arrête ---
Invoke-Step "1. Build dbt + tests de schéma" { Push-Location dbt; try { dbt build } finally { Pop-Location } }
Invoke-Step "2. Contrôle de gouvernance dbt (description + owner)" { Push-Location dbt; try { python check_governance.py } finally { Pop-Location } }
Invoke-Step "3. Export pseudonymisé + vérification SHA-256 du manifest" { python -m src.custodian.verify_rebuild }
Invoke-Step "4. Tests unitaires (RBAC 90 jours, PII, k-anonymat, équité, drift, RACI)" { python -m pytest tests -q }
Invoke-Step "5a. Contrat ODCS v3.0.2 : lint" { datacontract lint governance/churn_contract.yaml }
Invoke-Step "5b. Contrat ODCS v3.0.2 : test sur les données" { datacontract test governance/churn_contract.yaml }
Invoke-Step "6. PII gate" { python -m src.qp.pii_check }
Invoke-Step "7. Entraînement reproductible" { python -m src.custodian.train }
Invoke-Step "8. Audit d'équité (k-anonymat k >= 5)" { python -m src.qp.fairness_audit }
Invoke-Step "9. RACI (un seul A par tâche)" { python governance/check_raci.py }

# --- Gates de gouvernance : leur échec bloque l'approbation, pas l'exécution ---
Write-Host "`n== 10. Gates de gouvernance : équité (D5) et drift (D6)" -ForegroundColor Cyan
python -m src.qp.fairness_check
python -m src.qp.drift_check

Write-Host "`n== 11. Verdict" -ForegroundColor Cyan
if ($Strict) { python -m src.qp.verdict --strict } else { python -m src.qp.verdict }
$verdictExit = $LASTEXITCODE

Write-Host ""
if ($verdictExit -ne 0) {
    Write-Host "Contrôles techniques OK, mais verdict NO-GO en mode -Strict." -ForegroundColor Red
    exit $verdictExit
}
Write-Host "Pipeline terminé : tous les contrôles techniques passent. Verdict de gouvernance : voir reports/governance_verdict.json" -ForegroundColor Green
