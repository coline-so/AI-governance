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

Write-Host "5. Contrôle PII gate..." -ForegroundColor Cyan
python -m src.qp.pii_check
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "6. Entraînement reproductible du modèle..." -ForegroundColor Cyan
python -m src.custodian.train
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

python -m src.qp.fairness_audit
python -m src.qp.fairness_check
python -m src.qp.drift_check

Write-Host "Pipeline complet terminé avec succès !" -ForegroundColor Green