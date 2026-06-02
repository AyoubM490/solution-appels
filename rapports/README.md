# Rapports LaTeX — solution-appels

Cinq rapports `.tex` documentant l'évolution du projet sur ses quatre branches Git, plus une synthèse globale.

## Fichiers

| Fichier | Sujet | Branche associée |
|---|---|---|
| `rapport-static-2-personnes.tex`        | POC initial, 2 utilisateurs codés en dur                              | `static-2-personnes` |
| `rapport-etape1-connexion-automatique.tex` | Inscription dynamique, `users-service`, AES-256-GCM, `mod_xml_curl` | `etape1-connextion-automatique` |
| `rapport-etape2-scalabilite.tex`        | Kamailio + NGINX + Redis + PgBouncer + pool FreeSWITCH                | `etape2-scalabilite` |
| `rapport-etape3-k8s.tex`                | Kubernetes (k3d), hostNetwork, init-containers, monitoring            | `etape3-scalabilite-k8s` |
| `rapport-evolution.tex`                 | Synthèse + plan d'intégration dans un SI existant                     | — |

`common.tex` contient le préambule mutualisé (packages, couleurs, styles TikZ, listings).

## Compilation

### Option 1 — Overleaf (sans installation)

1. Crée un nouveau projet (ou un dossier `rapports/` dans un projet existant) sur [overleaf.com](https://www.overleaf.com).
2. Upload **les 5 fichiers `.tex` + `common.tex`**.
3. Choisis comme document principal celui que tu veux compiler.
4. Compilateur : **pdfLaTeX** (le défaut).

### Option 2 — MiKTeX local (Windows)

```powershell
winget install MiKTeX.MiKTeX
# (relancer le shell)
cd rapports
pdflatex rapport-static-2-personnes.tex
pdflatex rapport-static-2-personnes.tex   # 2e passe pour TOC + références
```

À répéter pour chaque rapport. MiKTeX installe automatiquement les packages manquants à la première compilation.

### Option 3 — Tectonic (binaire portable, simple)

```powershell
winget install TectonicTypesetting.Tectonic
cd rapports
tectonic rapport-static-2-personnes.tex
tectonic rapport-etape1-connexion-automatique.tex
tectonic rapport-etape2-scalabilite.tex
tectonic rapport-etape3-k8s.tex
tectonic rapport-evolution.tex
```

Tectonic télécharge les packages à la volée et fait les deux passes automatiquement.

### Option 4 — Tout compiler d'un coup

Le script `build.ps1` enchaîne les compilations :

```powershell
cd rapports
.\build.ps1
```

## Dépendances LaTeX

Tous les packages utilisés sont standard (présents dans MiKTeX/TeX Live de base) :

```
inputenc, fontenc, babel (french), lmodern, microtype, geometry,
graphicx, xcolor, tikz, listings, enumitem, hyperref, booktabs,
tabularx, titlesec, fancyhdr, caption
```

Bibliothèques TikZ : `positioning, arrows.meta, calc, shapes.geometric, fit, backgrounds`.

## Sortie attendue

Cinq PDF dans le même dossier, totalisant ~80-100 pages selon les choix de mise en page.
