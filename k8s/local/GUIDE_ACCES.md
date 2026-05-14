# Guide d'accès — Stack Appels sur Kubernetes (k3d)

## 1. Vérifier que le cluster est actif

```powershell
$env:PATH += ";$env:LOCALAPPDATA\k3d"
kubectl get pods -n calls
```

Tous les pods doivent être `1/1 Running`. Si le cluster n'est pas démarré :

```powershell
k3d cluster start calls
```

---

## 2. Interfaces accessibles

| Quoi | URL | Login |
|---|---|---|
| **Application web** | http://localhost:30003 | — |
| **Application via NGINX** | http://localhost:30080 | — |
| **Grafana** (monitoring) | http://localhost:30030 | `admin` / `calls_grafana` |
| **Prometheus** (métriques) | http://localhost:30390 | — |

---

## 3. Utiliser l'application web

Ouvrir → http://localhost:30003

L'interface utilise **JsSIP** pour les appels WebRTC. Paramètres de connexion SIP :

- **SIP domain** : `localhost`
- **WebSocket** : `ws://localhost:30066`
- **Username / Password** : les identifiants créés via l'API (voir section 4)

---

## 4. Créer des utilisateurs

Les utilisateurs doivent être créés avant de pouvoir se connecter dans l'interface.

```powershell
# Créer alice
curl.exe -X POST http://localhost:30080/api/users/register `
  -H "Content-Type: application/json" `
  -d '{"username":"alice","password":"alice123","display_name":"Alice"}'

# Créer bob
curl.exe -X POST http://localhost:30080/api/users/register `
  -H "Content-Type: application/json" `
  -d '{"username":"bob","password":"bob123","display_name":"Bob"}'

# Lister tous les utilisateurs
curl.exe http://localhost:30080/api/users
```

L'extension SIP est assignée automatiquement par le serveur.

---

## 5. Obtenir une session SIP

```powershell
curl.exe -X POST http://localhost:30080/api/users/session `
  -H "Content-Type: application/json" `
  -d '{"username":"alice","password":"alice123"}'
```

Retourne les credentials SIP (`sip_user`, `sip_password`, `extension`) à utiliser dans JsSIP.

---

## 6. Monitoring — Grafana

1. Ouvrir http://localhost:30030
2. Login : `admin` / `calls_grafana`
3. Aller dans **Dashboards → Calls Dashboard**

Métriques disponibles :

| Métrique | Description |
|---|---|
| `users_total` | Nombre d'utilisateurs en base |
| `http_requests_total` | Requêtes HTTP par endpoint |
| `http_request_duration_seconds` | Latence API (p50, p95, p99) |
| `nodejs_heap_used_bytes` | Mémoire heap Node.js |
| `registration_attempts_total` | Tentatives d'enregistrement SIP |

---

## 7. Prometheus — Métriques brutes

Ouvrir http://localhost:30390

Requêtes utiles dans l'interface :

```promql
# Requêtes HTTP totales par endpoint
http_requests_total

# Latence p95 sur 5 minutes
histogram_quantile(0.95, rate(http_request_duration_seconds_bucket[5m]))

# Utilisateurs en base
users_total

# Extensions disponibles
extensions_available

# Taux d'erreurs HTTP 5xx
rate(http_requests_total{status=~"5.."}[5m])
```

---

## 8. Commandes kubectl essentielles

```powershell
# État de tous les pods
kubectl get pods -n calls

# Logs en temps réel
kubectl logs -f deploy/users-service -n calls
kubectl logs -f deploy/kamailio -n calls
kubectl logs -f deploy/freeswitch -n calls
kubectl logs -f deploy/nginx -n calls

# Entrer dans un pod (debug)
kubectl exec -it deploy/users-service -n calls -- sh
kubectl exec -it postgres-0 -n calls -- psql -U calls -d calls_db

# Redémarrer un service
kubectl rollout restart deploy/users-service -n calls

# Consommation ressources
kubectl top pods -n calls
```

---

## 9. Cycle de vie du cluster

```powershell
# Arrêter sans supprimer (libère la RAM)
k3d cluster stop calls

# Redémarrer
k3d cluster start calls

# Supprimer complètement
k3d cluster delete calls

# Recréer depuis zéro (après suppression)
cd C:\Users\PC\solution-appels\k8s\local
.\deploy.ps1 -WithMonitoring
```

> **Note** : après un `k3d cluster start`, attendre ~30 secondes que tous les pods redémarrent.

---

## 10. Résolution des problèmes courants

| Problème | Cause | Solution |
|---|---|---|
| Pod en `ImagePullBackOff` | Image absente du cluster | `k3d image import <image>:tag -c calls` |
| `users-service` refuse la DB | pgbouncer pas encore prêt | Attendre 30–60 s, les retries automatiques prennent le relais |
| `kamailio` en CrashLoop | Erreur de config SIP | `kubectl logs deploy/kamailio -n calls` |
| Ports inaccessibles depuis le navigateur | Cluster arrêté | `k3d cluster list` puis `k3d cluster start calls` |
| Grafana sans données | Prometheus n'a pas encore scrapé | Attendre 1 min, vérifier http://localhost:30390/targets |
| `k3d` introuvable dans le terminal | PATH non chargé | Ajouter `$env:PATH += ";$env:LOCALAPPDATA\k3d"` |

---

## 11. Architecture de la stack

```
Navigateur
    │
    ├─ HTTP  → localhost:30080 → NGINX (pod) → users-service / web
    └─ WS    → localhost:30066 → NGINX (pod) → Kamailio → FreeSWITCH
                                                    │
                                               RTPEngine (media)

Données :
  users-service ──→ pgbouncer ──→ postgres
  users-service ──→ redis (cache / registrar)

Monitoring :
  Prometheus (localhost:30390) ──scrape──→ users-service /metrics
  Grafana    (localhost:30030) ──query──→ Prometheus
```
