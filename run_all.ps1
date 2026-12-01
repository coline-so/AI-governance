$ErrorActionPreference = "Stop"

Write-Host "1. Build dbt..." -ForegroundColor Cyan
Push-Location dbt
dbt build
if ($LASTEXITCODE -ne 0) { Pop-Location; exit $LASTEXITCODE }
Pop-Location

Write-Host "2. Export des datasets pseudonymisés..." -ForegroundColor Cyan
python -m src.custodian.export_training_set
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "3. Vérification de la reconstruction (SHA-256)..." -ForegroundColor Cyan
python -m src.custodian.verify_rebuild
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "4. Tests d'accès RBAC (90 jours)..." -ForegroundColor Cyan
pytest tests/test_access.py -v
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "5. Validation du contrat de données ODCS (v3.0.2)..." -ForegroundColor Cyan
datacontract lint governance\churn_contract.yaml
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
datacontract test governance\churn_contract.yaml
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "6. Contrôle PII gate..." -ForegroundColor Cyan
python -m src.qp.pii_check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "7. Entraînement reproductible du modèle..." -ForegroundColor Cyan
python -m src.custodian.train
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "8. Audit Fairness & Drift..." -ForegroundColor Cyan
python -m src.qp.fairness_audit
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

python -m src.qp.fairness_check
$fairnessExit = $LASTEXITCODE

python -m src.qp.drift_check
$driftExit = $LASTEXITCODE

if ($fairnessExit -ne 0) {
    Write-Host "ALERTE D5 : Écart d'équité détecté (voir reports/fairness_report.json)." -ForegroundColor Yellow
    exit $fairnessExit
}
if ($driftExit -ne 0) {
    Write-Host "ALERTE DRIFT : Dérive détectée (voir reports/drift_report.json)." -ForegroundColor Yellow
    exit $driftExit
}

Write-Host "Pipeline complet terminé avec succès !" -ForegroundColor Green