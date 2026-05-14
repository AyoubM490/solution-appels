# Kubernetes — Solution Appels (Phase 3.1)

## Déploiement complet

```bash
# 1. Créer le namespace
kubectl apply -f namespace.yaml

# 2. Secrets (adapter les valeurs avant de déployer)
kubectl apply -f secrets.yaml

# 3. Infrastructure
kubectl apply -f postgres.yaml
kubectl apply -f redis.yaml

# 4. Services applicatifs
kubectl apply -f users-service.yaml

# 5. SIP / Média
kubectl apply -f freeswitch.yaml
kubectl apply -f rtpengine.yaml
kubectl apply -f kamailio.yaml

# 6. Frontend + Load Balancer
kubectl apply -f nginx.yaml

# 7. Monitoring
kubectl apply -f monitoring.yaml
```

## Auto-scaling FreeSWITCH (HPA)

L'HPA `freeswitch-hpa` scale sur deux métriques :
- **`freeswitch_active_calls` > 120/pod** → +2 pods toutes les 15 s
- **CPU > 70%** → scale up

Pour activer la métrique `freeswitch_active_calls`, installer [prometheus-adapter](https://github.com/kubernetes-sigs/prometheus-adapter) :

```bash
helm install prometheus-adapter prometheus-community/prometheus-adapter \
  --namespace calls \
  --set prometheus.url=http://prometheus.calls.svc.cluster.local \
  --set prometheus.port=9090
```

Puis configurer la règle dans `values.yaml` :
```yaml
rules:
  custom:
    - seriesQuery: 'freeswitch_active_calls{namespace!="",pod!=""}'
      resources:
        overrides:
          namespace: {resource: "namespace"}
          pod:       {resource: "pod"}
      name:
        matches: "freeswitch_active_calls"
        as: "freeswitch_active_calls"
      metricsQuery: avg(<<.Series>>{<<.LabelMatchers>>}) by (<<.GroupBy>>)
```

## Accès aux services

| Service    | Port   | URL locale                 |
|------------|--------|----------------------------|
| Web app    | 80     | http://\<LoadBalancer-IP\> |
| WebSocket SIP | 5066 | ws://\<LoadBalancer-IP\>:5066 |
| Grafana    | 3001   | http://\<Grafana-LB-IP\>:3001 |
| Prometheus | 9090   | kubectl port-forward svc/prometheus 9090:9090 -n calls |

## Stockage des enregistrements (Phase 3.3 — local)

Les enregistrements sont stockés sur le PVC `recordings-pvc` (ReadWriteMany).  
Pour une solution cloud-native, remplacer par un upload S3/MinIO après chaque appel
en configurant `record_post_process_exec` dans le dialplan FreeSWITCH.

## Dimensionnement par défaut

| Composant     | Min | Max | Trigger scale-up       |
|---------------|-----|-----|------------------------|
| FreeSWITCH    | 3   | 20  | > 120 appels/pod ou CPU 70% |
| users-service | 2   | 8   | CPU 70%                |
| Kamailio      | 2   | 2   | Manuel                 |
| RTPEngine     | 2   | 2   | Manuel                 |
