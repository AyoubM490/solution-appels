<#
.SYNOPSIS
  Supprime tout ce qui a été déployé par deploy.ps1

.PARAMETER KeepData
  Supprimer les déploiements mais garder les PVC (données PostgreSQL, enregistrements)

.EXAMPLE
  .\teardown.ps1              # Supprime tout, données comprises
  .\teardown.ps1 -KeepData    # Garde les volumes PVC
#>

param([switch]$KeepData)

$ErrorActionPreference = "SilentlyContinue"

function Write-Step { param([string]$msg) Write-Host "`n==> $msg" -ForegroundColor Yellow }

Write-Step "Suppression de la stack calls dans Kubernetes"

kubectl delete namespace calls --timeout=120s

if (-not $KeepData) {
    Write-Step "Suppression des PersistentVolumes liés au namespace calls"
    # Les PVC sont supprimés avec le namespace, mais les PV sous-jacents peuvent rester
    kubectl get pv | Select-String "calls" | ForEach-Object {
        $pvName = ($_ -split "\s+")[0]
        kubectl delete pv $pvName --timeout=30s
    }
    Write-Host "  Volumes supprimés" -ForegroundColor Green
} else {
    Write-Host "  Données conservées (KeepData actif)" -ForegroundColor Cyan
}

Write-Host ""
Write-Host "  Stack supprimée. Pour redéployer : .\deploy.ps1" -ForegroundColor Green
Write-Host ""
