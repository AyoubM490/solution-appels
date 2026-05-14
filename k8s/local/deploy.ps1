<#
.SYNOPSIS
  Déploie la stack solution-appels sur Kubernetes local.

.DESCRIPTION
  - Construit les images Docker locales (FreeSWITCH, Kamailio, users-service, web)
  - Les charge dans minikube si nécessaire
  - Applique tous les manifests K8s dans l'ordre
  - Attend que les pods soient prêts
  - Affiche les URLs d'accès

.PARAMETER Target
  Cible K8s : "docker-desktop" (défaut), "minikube", "kind"

.PARAMETER SkipBuild
  Passer la construction des images (si déjà construites)

.PARAMETER WithMonitoring
  Inclure Prometheus + Grafana

.EXAMPLE
  .\deploy.ps1
  .\deploy.ps1 -Target minikube -WithMonitoring
  .\deploy.ps1 -SkipBuild
#>

param(
    [ValidateSet("docker-desktop", "minikube", "kind", "k3d")]
    [string]$Target = "docker-desktop",
    [switch]$SkipBuild,
    [switch]$WithMonitoring,
    [switch]$RecreateCluster
)

$ErrorActionPreference = "Stop"
$ROOT = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)

function Write-Step { param([string]$msg) Write-Host "`n==> $msg" -ForegroundColor Cyan }
function Write-OK   { param([string]$msg) Write-Host "    [OK] $msg" -ForegroundColor Green }
function Write-Warn { param([string]$msg) Write-Host "    [!]  $msg" -ForegroundColor Yellow }
function Fail       { param([string]$msg) Write-Host "`n[ERREUR] $msg" -ForegroundColor Red; exit 1 }

# ── 1. Vérifications préalables ───────────────────────────────────────────────

Write-Step "Vérification des prérequis"

if (-not (Get-Command kubectl -ErrorAction SilentlyContinue)) {
    Fail "kubectl non trouvé. Installer kubectl : https://kubernetes.io/docs/tasks/tools/"
}
if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    Fail "Docker non trouvé. Installer Docker Desktop."
}

# ── 1.b Cluster k3d : créer/recréer si demandé ────────────────────────────────
if ($Target -eq "k3d") {
    $env:PATH += ";$env:LOCALAPPDATA\k3d"
    if (-not (Get-Command k3d -ErrorAction SilentlyContinue)) {
        Fail "k3d non trouvé. Installer : winget install Rancher.k3d"
    }
    $existing = (k3d cluster list -o json 2>$null | ConvertFrom-Json) | Where-Object { $_.name -eq "calls" }
    if ($RecreateCluster -and $existing) {
        Write-Step "Suppression du cluster k3d existant"
        k3d cluster delete calls | Out-Null
        $existing = $null
    }
    if (-not $existing) {
        Write-Step "Création du cluster k3d 'calls'"
        $recordings = (Resolve-Path "$ROOT\freeswitch\recordings").Path
        Write-Host "  Bind mount recordings : $recordings → /data/recordings" -ForegroundColor Gray
        k3d cluster create calls `
            --servers 1 `
            --volume "${recordings}:/data/recordings@server:0" `
            --port "30003:30003@server:0" `
            --port "30030:30030@server:0" `
            --port "30066:30066@server:0" `
            --port "30080:30080@server:0" `
            --port "30390:30390@server:0" `
            --k3s-arg "--disable=traefik@server:0" | Out-Null
        if ($LASTEXITCODE -ne 0) { Fail "Échec de création du cluster k3d" }
        Write-OK "Cluster k3d créé"
    } else {
        Write-OK "Cluster k3d 'calls' déjà présent (réutilisé)"
    }
    # Patch kubeconfig : k3d écrit host.docker.internal qui ne résout pas dans
    # certains shells Windows ; on force localhost.
    $rawKubeconfig = k3d kubeconfig write calls
    $env:KUBECONFIG = "$env:TEMP\k3d-calls.yaml"
    (Get-Content $rawKubeconfig) -replace 'host.docker.internal', 'localhost' | Set-Content $env:KUBECONFIG
    Write-OK "KUBECONFIG : $env:KUBECONFIG"
}

$ctx = kubectl config current-context 2>$null
if (-not $ctx) { Fail "Aucun contexte kubectl actif. Vérifier Docker Desktop → Settings → Kubernetes → Enable Kubernetes" }
Write-OK "Contexte kubectl : $ctx"

# Attendre que le cluster répond (Docker Desktop prend 2-4 min à démarrer K8s)
Write-Host "  Attente du cluster K8s (max 5 min)..." -ForegroundColor Gray
Write-Host "  → Si Docker Desktop est ouvert, aller dans Settings → Kubernetes → Enable Kubernetes" -ForegroundColor DarkYellow
$waited = 0
$ready  = $false
while ($waited -lt 300) {
    $out = kubectl cluster-info 2>&1
    if ($LASTEXITCODE -eq 0) { $ready = $true; break }
    Write-Host "    [$waited s] Cluster pas encore prêt, nouvelle tentative dans 10 s..." -ForegroundColor DarkGray
    Start-Sleep -Seconds 10
    $waited += 10
}
if (-not $ready) { Fail "Cluster K8s toujours inaccessible après 5 min.`n  Vérifier Docker Desktop → Settings → Kubernetes → Enable Kubernetes → Apply & Restart" }
Write-OK "Cluster K8s accessible"

# ── 2. Construction des images Docker ─────────────────────────────────────────

if (-not $SkipBuild) {
    Write-Step "Construction des images Docker locales"

    # Pour minikube : utiliser le daemon Docker de minikube
    if ($Target -eq "minikube") {
        Write-Warn "minikube détecté — pointage sur le daemon Docker de minikube"
        & minikube docker-env --shell powershell | Invoke-Expression
    }

    $images = @(
        @{ name = "calls-freeswitch:local"; context = "$ROOT\freeswitch" },
        @{ name = "calls-kamailio:local";   context = "$ROOT\kamailio" },
        @{ name = "calls-users:local";      context = "$ROOT\users-service" },
        @{ name = "calls-web:local";        context = "$ROOT\app" }
    )

    foreach ($img in $images) {
        Write-Host "  Building $($img.name)..." -ForegroundColor Gray
        docker build -t $img.name $img.context
        if ($LASTEXITCODE -ne 0) { Fail "Échec du build de $($img.name)" }
        Write-OK $img.name
    }

    # Pour kind : charger les images dans le cluster
    if ($Target -eq "kind") {
        Write-Step "Chargement des images dans kind"
        foreach ($img in $images) {
            kind load docker-image $img.name
            Write-OK "Chargé : $($img.name)"
        }
    }
    # Pour k3d : importer les images dans le cluster
    if ($Target -eq "k3d") {
        Write-Step "Import des images dans k3d"
        $imgNames = $images | ForEach-Object { $_.name }
        k3d image import @imgNames -c calls | Out-Null
        if ($LASTEXITCODE -ne 0) { Fail "Échec import des images dans k3d" }
        Write-OK "Images importées dans k3d"
    }
} else {
    Write-Warn "SkipBuild actif — construction des images ignorée"
}

# ── 3. Application des manifests K8s ──────────────────────────────────────────

Write-Step "Application des manifests Kubernetes"

$manifestDir = $PSScriptRoot

$manifests = @(
    "00-namespace.yaml",
    "01-configmaps.yaml",
    "02-secrets.yaml",
    "03-postgres.yaml",
    "04-redis.yaml",
    "05-users-service.yaml",
    "06-freeswitch.yaml",
    "07-kamailio.yaml",
    "08-nginx-web.yaml"
)

if ($WithMonitoring) {
    $manifests += "09-monitoring.yaml"
    $manifests += "10-grafana-provisioning.yaml"
}

foreach ($f in $manifests) {
    $path = Join-Path $manifestDir $f
    if (-not (Test-Path $path)) { Write-Warn "Fichier manquant : $f (ignoré)" ; continue }
    kubectl apply -f $path | Out-Null
    Write-OK $f
}

# ── 4. Attente que les pods soient prêts ─────────────────────────────────────

Write-Step "Attente du démarrage des pods (max 5 min)"

$deployments = @("postgres", "pgbouncer", "redis", "users-service", "freeswitch", "kamailio", "nginx", "web")
if ($WithMonitoring) { $deployments += @("prometheus", "grafana") }

foreach ($dep in $deployments) {
    Write-Host "  Attente de $dep..." -ForegroundColor Gray
    # postgres est un StatefulSet
    if ($dep -eq "postgres") {
        kubectl rollout status statefulset/postgres -n calls --timeout=300s 2>$null | Out-Null
    } else {
        kubectl rollout status deployment/$dep -n calls --timeout=300s 2>$null | Out-Null
    }
    if ($LASTEXITCODE -ne 0) {
        Write-Warn "$dep pas encore prêt — vérifier : kubectl get pods -n calls"
    } else {
        Write-OK "$dep prêt"
    }
}

# ── 5. Affichage des URLs ─────────────────────────────────────────────────────

Write-Host ""
Write-Host "══════════════════════════════════════════════════════" -ForegroundColor Magenta
Write-Host "  Stack déployée sur Kubernetes local ($Target)" -ForegroundColor Magenta
Write-Host "══════════════════════════════════════════════════════" -ForegroundColor Magenta
Write-Host ""
Write-Host "  Interface web    : http://localhost:30003" -ForegroundColor White
Write-Host "  Web via NGINX    : http://localhost:30080" -ForegroundColor White
Write-Host "  WebSocket SIP    : ws://localhost:30066" -ForegroundColor White

if ($WithMonitoring) {
    Write-Host ""
    Write-Host "  Prometheus       : http://localhost:30390" -ForegroundColor White
    Write-Host "  Grafana          : http://localhost:30030  (admin / calls_grafana)" -ForegroundColor White
}

Write-Host ""
Write-Host "  Logs en direct   : kubectl logs -f deploy/users-service -n calls" -ForegroundColor Gray
Write-Host "  État des pods    : kubectl get pods -n calls" -ForegroundColor Gray
Write-Host "  Supprimer tout   : .\teardown.ps1" -ForegroundColor Gray
Write-Host ""

# ── 6. Vérification rapide du users-service ───────────────────────────────────

Start-Sleep -Seconds 3
try {
    $health = Invoke-WebRequest -Uri "http://localhost:30003/health" -TimeoutSec 5 -ErrorAction Stop
    Write-OK "users-service répond : $($health.Content)"
} catch {
    Write-Warn "users-service pas encore accessible (normal si les pods démarrent encore)"
    Write-Warn "Réessayer dans 30 s : Invoke-WebRequest http://localhost:30003/health"
}
