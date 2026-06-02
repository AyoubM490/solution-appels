# Build all LaTeX reports — solution-appels
# Detects available LaTeX engine (tectonic preferred, fallback to pdflatex)
# Usage: .\build.ps1
#        .\build.ps1 -Clean        : nettoie les .aux / .log / .toc / .out avant
#        .\build.ps1 -OnlyPdf      : ne garde que les .pdf et common.tex apres

param(
    [switch]$Clean,
    [switch]$OnlyPdf
)

$ErrorActionPreference = "Stop"
Push-Location $PSScriptRoot

$reports = @(
    "rapport-static-2-personnes.tex",
    "rapport-etape1-connexion-automatique.tex",
    "rapport-etape2-scalabilite.tex",
    "rapport-etape3-k8s.tex",
    "rapport-evolution.tex"
)

function Write-Step($msg) { Write-Host "==> $msg" -ForegroundColor Cyan }
function Write-OK($msg)   { Write-Host "    [OK] $msg" -ForegroundColor Green }
function Write-Err($msg)  { Write-Host "    [KO] $msg" -ForegroundColor Red }

if ($Clean) {
    Write-Step "Nettoyage des fichiers temporaires"
    Get-ChildItem -File | Where-Object { $_.Extension -in ".aux",".log",".toc",".out",".synctex.gz" } |
        ForEach-Object { Remove-Item $_.FullName -Force }
    Write-OK "Nettoye"
}

# Detection moteur
$engine = $null
if (Get-Command tectonic -ErrorAction SilentlyContinue) { $engine = "tectonic" }
elseif (Get-Command pdflatex -ErrorAction SilentlyContinue) { $engine = "pdflatex" }
elseif (Get-Command xelatex  -ErrorAction SilentlyContinue) { $engine = "xelatex" }

if (-not $engine) {
    Write-Err "Aucun moteur LaTeX trouve dans le PATH."
    Write-Host "  Installer l'un des suivants :" -ForegroundColor Yellow
    Write-Host "    winget install TectonicTypesetting.Tectonic   (recommande, portable)" -ForegroundColor Yellow
    Write-Host "    winget install MiKTeX.MiKTeX                  (complet)" -ForegroundColor Yellow
    Write-Host "  Ou utiliser Overleaf : https://www.overleaf.com" -ForegroundColor Yellow
    Pop-Location
    exit 1
}

Write-Step "Moteur detecte : $engine"

$ok = 0
$ko = 0

foreach ($r in $reports) {
    Write-Step "Compilation $r"
    if (-not (Test-Path $r)) {
        Write-Err "$r introuvable, skip"
        $ko++
        continue
    }
    try {
        if ($engine -eq "tectonic") {
            tectonic --keep-logs --keep-intermediates $r 2>&1 | Out-Null
        } else {
            # 2 passes pour TOC
            & $engine -interaction=nonstopmode -halt-on-error $r 2>&1 | Out-Null
            & $engine -interaction=nonstopmode -halt-on-error $r 2>&1 | Out-Null
        }
        $pdf = [System.IO.Path]::ChangeExtension($r, ".pdf")
        if (Test-Path $pdf) {
            Write-OK "Genere : $pdf"
            $ok++
        } else {
            Write-Err "PDF non genere pour $r (cf .log)"
            $ko++
        }
    } catch {
        Write-Err "$_"
        $ko++
    }
}

Write-Host ""
Write-Host "===========================================" -ForegroundColor Cyan
Write-Host "  $ok succes / $ko echecs" -ForegroundColor Cyan
Write-Host "===========================================" -ForegroundColor Cyan

if ($OnlyPdf) {
    Write-Step "Nettoyage des fichiers intermediaires"
    Get-ChildItem -File | Where-Object { $_.Extension -in ".aux",".log",".toc",".out",".synctex.gz" } |
        ForEach-Object { Remove-Item $_.FullName -Force }
    Write-OK "Ne reste que les .tex, .pdf, README.md"
}

Pop-Location
exit $(if ($ko -gt 0) { 1 } else { 0 })
