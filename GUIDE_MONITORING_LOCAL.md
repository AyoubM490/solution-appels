# Guide — Monitoring local & démarrage sans crasher Docker Desktop

> Ce guide explique comment lancer la stack par paliers, surveiller les ressources,
> interpréter les métriques et éviter de saturer votre machine.

---

## 1. Configuration Docker Desktop recommandée

Avant tout, régler les limites dans **Docker Desktop → Settings → Resources** :

| Paramètre | Valeur recommandée | Minimum absolu |
|---|---|---|
| CPUs | 4 | 2 |
| Memory | 4 GB | 3 GB |
| Swap | 1 GB | 512 MB |
| Disk image size | 30 GB | 20 GB |

> **Appliquer → Restart** après tout changement.

---

## 2. Démarrage par paliers (du plus léger au plus complet)

### Palier 1 — Stack core (tests d'appels, ~2 GB RAM)

**8 conteneurs** : postgres, pgbouncer, redis, users-service, freeswitch-1, kamailio, nginx, web

```powershell
# Depuis le dossier solution-appels
docker compose up -d
```

Vérifier que tout est sain :

```powershell
docker compose ps
```

Tous les conteneurs doivent afficher `Up` ou `Up (healthy)`.  
Accéder à l'interface : **http://localhost:3000**

---

### Palier 2 — Stack core + Monitoring (~2.5 GB RAM)

**+3 conteneurs** : prometheus, grafana, node-exporter

```powershell
docker compose --profile monitoring up -d
```

Accès aux dashboards :
- **Prometheus** : http://localhost:9090
- **Grafana** : http://localhost:3001 — `admin` / `calls_grafana`

---

### Palier 3 — Stack complète (~3.2 GB RAM)

**+2 conteneurs** : freeswitch-2, rtpengine

> ⚠️ **Attention Docker Desktop** : le profil `full` ouvre 202 ports UDP supplémentaires
> (20101-20200 pour RTP + 30000-30100 pour RTPEngine). Docker Desktop peut être lent
> au démarrage avec autant de ports UDP. Préférer le palier 2 pour le développement quotidien.

```powershell
docker compose --profile monitoring --profile full up -d
```

---

### Arrêts propres

```powershell
# Stopper sans supprimer les données
docker compose --profile monitoring --profile full down

# Stopper ET supprimer les volumes (repart de zéro — perd les utilisateurs inscrits)
docker compose --profile monitoring --profile full down -v
```

---

## 3. Surveiller les ressources en temps réel

### Vue globale Docker

```powershell
# Stats en direct (toutes les 2 s) avec les limites
docker stats --format "table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}\t{{.NetIO}}"
```

Exemple d'une sortie saine :

```
NAME                CPU %    MEM USAGE / LIMIT     MEM %    NET I/O
calls-web           0.1%     45MiB / 256MiB        17.6%    1.2kB / 800B
calls-users         0.4%     78MiB / 256MiB        30.5%    12kB / 8kB
freeswitch-1        1.2%     210MiB / 512MiB       41.0%    5kB / 3kB
calls-kamailio      0.8%     95MiB / 256MiB        37.1%    8kB / 6kB
calls-redis         0.1%     12MiB / 160MiB         7.5%    2kB / 1kB
calls-db            0.3%     42MiB / 512MiB         8.2%    4kB / 3kB
calls-prometheus    0.5%     80MiB / 256MiB        31.3%    ...
calls-grafana       0.2%     55MiB / 256MiB        21.5%    ...
```

### Seuils d'alerte

| Conteneur | Mémoire warning | CPU warning | Action |
|---|---|---|---|
| `calls-db` (postgres) | > 400 MB | > 80% | Vérifier les requêtes lentes |
| `freeswitch-1` | > 450 MB | > 80% | Appels en cours saturant |
| `calls-kamailio` | > 200 MB | > 70% | Trop de REGISTERs simultanés |
| `calls-users` | > 200 MB | > 70% | Fuite mémoire possible (redémarrer) |
| `calls-prometheus` | > 220 MB | > 50% | Réduire la rétention (déjà 7d local) |

---

## 4. Prometheus — Requêtes utiles

Accéder à http://localhost:9090/graph et coller ces requêtes.

### Utilisateurs et pool d'extensions

```promql
# Utilisateurs inscrits actifs
calls_users_total

# Extensions libres restantes (alerter si < 1000)
calls_extensions_available

# Taux d'inscription (inscriptions/minute)
rate(calls_registration_attempts_total{status="success"}[5m]) * 60

# Taux d'erreur d'inscription (doit être 0 en local)
rate(calls_registration_attempts_total{status="error"}[5m])
```

### Trafic HTTP

```promql
# Requêtes par seconde sur chaque route
sum(rate(calls_http_requests_total[1m])) by (route)

# Latence médiane (p50) par route
histogram_quantile(0.50, sum(rate(calls_http_request_duration_seconds_bucket[1m])) by (le, route))

# Latence p95 (à surveiller — doit rester < 200ms en local)
histogram_quantile(0.95, sum(rate(calls_http_request_duration_seconds_bucket[1m])) by (le, route))

# Codes d'erreur HTTP (4xx et 5xx)
sum(rate(calls_http_requests_total{status=~"[45].."}[5m])) by (route, status)
```

### Santé des services

```promql
# Service users-service en ligne ? (1 = oui, absent = non)
up{job="users-service"}

# CPU process users-service (%)
rate(calls_node_process_cpu_seconds_total[1m]) * 100

# Mémoire heap Node.js
calls_node_nodejs_heap_size_used_bytes / 1024 / 1024   # en MB

# Connexions actives Node.js
calls_node_nodejs_active_handles_total
```

### Ressources système (node-exporter)

```promql
# CPU hôte global (VM Linux Docker Desktop)
100 - (avg(rate(node_cpu_seconds_total{mode="idle"}[1m])) * 100)

# Mémoire disponible
node_memory_MemAvailable_bytes / 1024 / 1024   # en MB

# Espace disque restant pour postgres_data et prometheus_data
node_filesystem_avail_bytes{mountpoint="/"}  / 1024 / 1024 / 1024  # en GB
```

---

## 5. Grafana — Tableau de bord "Solution Appels"

Le dashboard est provisionné automatiquement au démarrage de Grafana.

**Accès** : http://localhost:3001 → `admin` / `calls_grafana`

Le dashboard s'ouvre par défaut à l'URL :  
http://localhost:3001/d/calls-app-main

### Panneaux et leur interprétation

| Panneau | Valeur normale | Alerte |
|---|---|---|
| **Utilisateurs inscrits** | Croît selon les tests | > 9 000 → étendre le pool |
| **Extensions disponibles** | Proche de 99 000 en dev | < 1 000 → critique |
| **Inscriptions (1h)** | 0 si aucun test | — |
| **Connexions SIP (1h)** | 0 si aucun test | — |
| **Requêtes HTTP/s** | Pics lors des actions UI | Baseline > 10/s inhabituel |
| **Latence p95** | < 50 ms en local | > 500 ms = problème DB |
| **CPU process** | < 5% au repos | > 70% = surcharge |
| **Heap Node.js** | < 80 MB au repos | > 200 MB = fuite mémoire |
| **CPU hôte** | < 20% au repos | > 80% = saturation |
| **Erreurs inscriptions** | 0 | Toute erreur = investigation |

### Ajouter une alerte Grafana (optionnel)

1. Ouvrir un panneau → Edit → onglet **Alert**
2. Créer une règle sur `calls_extensions_available < 1000`
3. Notification : **Contact points** → Email ou webhook

---

## 6. Logs des conteneurs

```powershell
# Voir les logs en temps réel d'un conteneur
docker logs -f calls-users
docker logs -f freeswitch-1
docker logs -f calls-kamailio

# 50 dernières lignes sans follow
docker logs --tail 50 calls-db

# Logs de tous les services en même temps (bien filtrer)
docker compose logs -f --tail 20
```

### Logs clés à surveiller

```powershell
# Enregistrements SIP réussis (FreeSWITCH)
docker logs freeswitch-1 2>&1 | Select-String "REGISTER"

# Connexions WebSocket (Kamailio)
docker logs calls-kamailio 2>&1 | Select-String "WebSocket"

# Erreurs d'inscription utilisateurs
docker logs calls-users 2>&1 | Select-String "Erreur"

# Requêtes XML FreeSWITCH (cache hit vs miss)
docker logs calls-users 2>&1 | Select-String "xml_curl"
```

---

## 7. Commandes de diagnostic rapide

```powershell
# Test users-service directement
Invoke-WebRequest -Uri http://localhost:3001/health | Select-Object -Expand Content

# Inscrire un utilisateur test
Invoke-WebRequest -Uri http://localhost:3001/api/users/register `
  -Method POST `
  -ContentType "application/json" `
  -Body '{"display_name":"Test Local"}' | Select-Object -Expand Content

# Rechercher des utilisateurs
Invoke-WebRequest -Uri "http://localhost:3001/api/users?q=Test" | Select-Object -Expand Content

# Vérifier Prometheus scrape les cibles
Invoke-WebRequest -Uri http://localhost:9090/api/v1/targets | Select-Object -Expand Content

# Vérifier les métriques brutes du users-service
Invoke-WebRequest -Uri http://localhost:3001/metrics | Select-Object -Expand Content

# Connexion directe à PostgreSQL (debug)
docker exec -it calls-pgbouncer psql -h postgres -U calls -d calls -c "SELECT count(*) FROM users"

# Vérifier le pool d'extensions
docker exec -it calls-pgbouncer psql -h postgres -U calls -d calls `
  -c "SELECT count(*) as libres FROM extension_pool WHERE allocated = false"
```

---

## 8. Réduction de charge si le PC rame

### Option A — Désactiver le monitoring temporairement

```powershell
docker compose stop calls-prometheus calls-grafana calls-node-exporter
```

Redémarrer :

```powershell
docker compose --profile monitoring up -d prometheus grafana node-exporter
```

### Option B — Baisser la fréquence Prometheus

Éditer `monitoring/prometheus.yml` et passer `scrape_interval` de `15s` à `60s` :

```yaml
global:
  scrape_interval: 60s
```

Puis recharger à chaud (sans redémarrer) :

```powershell
Invoke-WebRequest -Uri http://localhost:9090/-/reload -Method POST
```

### Option C — Réduire la rétention des données Prometheus

Dans `docker-compose.yml`, modifier l'argument de Prometheus :

```yaml
- "--storage.tsdb.retention.time=1d"   # 1 jour au lieu de 7
- "--storage.tsdb.retention.size=200MB"
```

Puis :

```powershell
docker compose --profile monitoring up -d prometheus
```

### Option D — Stack ultra-légère (sans PgBouncer ni Redis)

Pour un test rapide uniquement, connecter `users-service` directement à Postgres :

```powershell
# Stopper les services non essentiels
docker compose stop calls-pgbouncer calls-redis
# Puis mettre PGHOST=postgres dans users-service temporairement
```

> ⚠️ Ne pas faire en production. Redis est aussi utilisé par Kamailio.

---

## 9. Résumé des URLs locales

| Service | URL | Identifiants |
|---|---|---|
| Interface web | http://localhost:3000 | — |
| users-service health | http://localhost:3001/health | — |
| users-service métriques | http://localhost:3001/metrics | — |
| Prometheus | http://localhost:9090 | — |
| Grafana | http://localhost:3001 | admin / calls_grafana |
| PostgreSQL (debug) | localhost:5433 | calls / calls_secret |
| Redis (debug) | localhost:6379 | — |
| WebSocket SIP | ws://localhost:5066 | — |

> **Note** : Grafana (3001) et users-service (3001) partagent le même port.  
> Grafana est uniquement accessible quand le profil `monitoring` est actif.  
> Sans ce profil, le port 3001 n'est pas mappé.

---

## 10. Ordre de démarrage et dépendances

```
postgres ──healthcheck──▶ pgbouncer ──▶ users-service ──▶ freeswitch-1
                                   └──▶                 ──▶ kamailio ──▶ nginx ──▶ web
redis ──healthcheck──────────────────▶ users-service
                    └────────────────▶ kamailio
```

Si un conteneur ne démarre pas, vérifier son dépendant :

```powershell
# Voir l'état détaillé et les raisons d'échec
docker inspect calls-users --format "{{.State.Status}} | {{.State.Error}}"
```

---

## 11. Consommation RAM estimée par palier

| Palier | Conteneurs | RAM totale estimée | RAM Docker Desktop recommandée |
|---|---|---|---|
| Core seul | 8 | ~1.6 GB | 3 GB |
| Core + Monitoring | 11 | ~2.1 GB | 4 GB |
| Complet (all profiles) | 13 | ~3.0 GB | 5 GB |

> Les valeurs sont des pics maximum avec les limites définies dans `docker-compose.yml`.
> En pratique au repos, la consommation est 40–50% inférieure.
