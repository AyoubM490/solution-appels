# Kubernetes Local — Solution Appels

Guide complet pour déployer et tester la stack sur Kubernetes en local.

---

## Prérequis

| Outil | Version min | Vérifier |
|---|---|---|
| Docker Desktop | 4.x | `docker --version` |
| kubectl | 1.28+ | `kubectl version --client` |
| Kubernetes activé | — | Docker Desktop → Settings → Kubernetes → ✅ Enable |

> **Ressources recommandées Docker Desktop :** 4 CPU, 6 GB RAM, 30 GB disque  
> (Settings → Resources → Advanced)

---

## Démarrage rapide (Docker Desktop Kubernetes)

### Étape 1 — Activer Kubernetes dans Docker Desktop

1. Ouvrir **Docker Desktop → Settings → Kubernetes**
2. Cocher **Enable Kubernetes**
3. Cliquer **Apply & Restart** (prend 2–5 min la première fois)
4. Vérifier : `kubectl config current-context` → doit afficher `docker-desktop`

### Étape 2 — Déployer la stack core

```powershell
cd solution-appels\k8s\local
.\deploy.ps1
```

Le script :
1. Construit les 4 images Docker locales
2. Applique tous les manifests dans l'ordre
3. Attend que chaque pod soit `Running`
4. Affiche les URLs

### Étape 3 — Déployer avec le monitoring

```powershell
.\deploy.ps1 -WithMonitoring
```

---

## URLs d'accès

| Service | URL | Notes |
|---|---|---|
| Interface web | http://localhost:30003 | Application principale |
| Interface via NGINX | http://localhost:30080 | Via reverse proxy |
| WebSocket SIP | ws://localhost:30066 | JsSIP se connecte ici |
| Prometheus | http://localhost:30090 | Avec `-WithMonitoring` |
| Grafana | http://localhost:30030 | `admin` / `calls_grafana` |

> **Différence avec Docker Compose** : les ports NodePort sont dans la plage 30000+.  
> Le WebSocket SIP est sur `30066` au lieu de `5066`.  
> La webapp est préconfigurée avec `SIP_WS_PORT=30066`.

---

## Commandes kubectl essentielles

```powershell
# État de tous les pods
kubectl get pods -n calls

# Logs en direct
kubectl logs -f deploy/users-service -n calls
kubectl logs -f deploy/kamailio -n calls
kubectl logs -f deploy/freeswitch -n calls

# Entrer dans un conteneur
kubectl exec -it deploy/users-service -n calls -- sh

# Connexion directe à PostgreSQL (debug)
kubectl exec -it statefulset/postgres -n calls -- psql -U calls -d calls

# Requêtes SQL utiles
kubectl exec -it statefulset/postgres -n calls -- \
  psql -U calls -d calls -c "SELECT count(*) FROM users"

kubectl exec -it statefulset/postgres -n calls -- \
  psql -U calls -d calls -c "SELECT count(*) FROM extension_pool WHERE allocated=false"

# Voir les ressources consommées
kubectl top pods -n calls

# Describe un pod qui ne démarre pas
kubectl describe pod -l app=kamailio -n calls

# Voir les events du namespace
kubectl get events -n calls --sort-by='.lastTimestamp'
```

---

## Vérifier que la stack fonctionne

```powershell
# 1. Tous les pods doivent être Running
kubectl get pods -n calls
# NAME                            READY   STATUS    RESTARTS   AGE
# freeswitch-xxx                  1/1     Running   0          2m
# grafana-xxx                     1/1     Running   0          2m
# kamailio-xxx                    1/1     Running   0          2m
# nginx-xxx                       1/1     Running   0          2m
# pgbouncer-xxx                   1/1     Running   0          2m
# postgres-0                      1/1     Running   0          3m
# prometheus-xxx                  1/1     Running   0          2m
# redis-xxx                       1/1     Running   0          3m
# users-service-xxx               1/1     Running   0          2m
# web-xxx                         1/1     Running   0          2m

# 2. Health check users-service
Invoke-WebRequest http://localhost:30003/health

# 3. Inscrire un utilisateur test
Invoke-WebRequest -Uri http://localhost:30003/api/users/register `
  -Method POST -ContentType "application/json" `
  -Body '{"display_name":"Alice K8s"}' | Select-Object -Expand Content
# → {"display_name":"Alice K8s","extension":"1000"}

# 4. Inscrire un 2ème utilisateur
Invoke-WebRequest -Uri http://localhost:30003/api/users/register `
  -Method POST -ContentType "application/json" `
  -Body '{"display_name":"Bob K8s"}' | Select-Object -Expand Content
# → {"display_name":"Bob K8s","extension":"1001"}

# 5. Ouvrir 2 onglets sur http://localhost:30003
#    Rechercher "Alice K8s" → Se connecter → Rechercher "Bob K8s" → Appeler
```

---

## Mise à jour du code (rebuild + redéploiement)

Après modification du code :

```powershell
# Reconstruire seulement les images modifiées et redéployer
.\deploy.ps1 -SkipBuild:$false

# Ou reconstruire manuellement une seule image et forcer le redéploiement
docker build -t calls-users:local ..\..\..\users-service
kubectl rollout restart deploy/users-service -n calls
```

---

## Utiliser minikube (alternative)

```powershell
# Installer minikube
winget install Kubernetes.minikube

# Démarrer avec suffisamment de ressources
minikube start --cpus=4 --memory=6144 --disk-size=30g

# Déployer (le script pointe automatiquement sur le daemon minikube)
.\deploy.ps1 -Target minikube -WithMonitoring

# Accéder aux services (minikube tunnels les NodePorts)
minikube service nginx -n calls --url
minikube service web   -n calls --url

# Arrêter minikube
minikube stop
```

---

## Utiliser kind (alternative ultra-légère)

```powershell
# Installer kind
winget install Kubernetes.kind

# Créer un cluster
kind create cluster --name calls

# Déployer (le script charge automatiquement les images dans kind)
.\deploy.ps1 -Target kind -WithMonitoring

# Pour accéder aux NodePorts avec kind, utiliser port-forward
kubectl port-forward svc/web   30003:3000 -n calls &
kubectl port-forward svc/nginx 30066:5066 -n calls &
kubectl port-forward svc/nginx 30080:80   -n calls &

# Supprimer le cluster
kind delete cluster --name calls
```

---

## Dépannage courant

### Pod en `CrashLoopBackOff`

```powershell
kubectl logs deploy/<nom> -n calls --previous
kubectl describe pod -l app=<nom> -n calls
```

Causes fréquentes :
- **postgres** : PVC pas prêt → attendre 30 s et vérifier `kubectl get pvc -n calls`
- **kamailio** : Config invalide → vérifier les logs `kamailio -c ...`
- **users-service** : PostgreSQL pas encore démarré → redémarrer : `kubectl rollout restart deploy/users-service -n calls`

### Pod en `Pending`

```powershell
kubectl describe pod -l app=<nom> -n calls | Select-String "Events" -Context 0,10
```

Causes fréquentes :
- Pas de StorageClass disponible → `kubectl get storageclass`
- Ressources insuffisantes → `kubectl describe node`

### FreeSWITCH ne répond pas au SIP

```powershell
# Vérifier que le pod utilise bien hostNetwork
kubectl get pod -l app=freeswitch -n calls -o yaml | Select-String "hostNetwork"

# Vérifier les logs FreeSWITCH
kubectl logs deploy/freeswitch -n calls | Select-String -Pattern "ERROR|WARN|Started"
```

### WebSocket SIP ne se connecte pas

1. Vérifier que NGINX est `Running` : `kubectl get pod -l app=nginx -n calls`
2. Vérifier la résolution DNS interne : `kubectl exec -it deploy/nginx -n calls -- nslookup kamailio.calls.svc.cluster.local`
3. Tester NGINX health : `Invoke-WebRequest http://localhost:30080/nginx-health`

### Prometheus ne scrape pas

```powershell
# Voir les targets Prometheus
Start-Process "http://localhost:30090/targets"

# Vérifier que les pods ont les annotations requises
kubectl get pods -n calls -o yaml | Select-String "prometheus.io/scrape"
```

---

## Nettoyer / tout supprimer

```powershell
# Supprimer la stack (garde les données)
.\teardown.ps1 -KeepData

# Supprimer la stack ET les données
.\teardown.ps1

# Supprimer aussi le cluster K8s (Docker Desktop)
# → Docker Desktop → Settings → Kubernetes → Reset Kubernetes Cluster
```

---

## Architecture dans K8s local

```
Windows browser
    │
    ▼ ws://localhost:30066
[NodePort 30066]
    │
    ▼
nginx (ClusterIP 5066)
    │
    ▼ HTTP upgrade → WS
kamailio:5088  (ClusterIP)
    │
    ├─► register → PostgreSQL (via pgbouncer)
    ├─► INVITE → freeswitch:5062 (ClusterIP → hostNetwork pod)
    └─► INVITE(reply) → browser WebSocket

freeswitch (hostNetwork=true)
    │
    ├─► mod_xml_curl → users-service:3001
    ├─► Bridge → kamailio:5080
    └─► RTP 20000-20100 (ports directs VM → localhost Windows)

users-service:3001
    ├─► /metrics → Prometheus:9090 (NodePort 30090)
    └─► /api/*   → web proxy

Grafana (NodePort 30030) ←── Prometheus ←── users-service /metrics
```
