# Appels 1-to-1 (Node.js + FreeSWITCH)

Application minimale pour appels audio entre **2 utilisateurs uniquement** :
- extension `1001`
- extension `1002`

Fonctionnalités :
- appel sortant / entrant
- boutons **Accepter** / **Refuser** pour appel entrant
- bouton **muet micro**
- enregistrement automatique en **WAV** (PCM, fiable sans `mod_shout` / MP3)

## Pourquoi `SIP_SERVER` et le domaine FreeSWITCH

Avec FreeSWITCH dans Docker, un REGISTER en `sip:1002@localhost` peut faire que le serveur tente de joindre le contact « localhost » **depuis le conteneur**, donc pas le navigateur sur l’hôte : l’appel entrant ne sonne pas.

**Correction appliquée** : le navigateur charge `/config` (Node). Le **domaine SIP** (`sip:user@…`) doit rester aligné avec `domain` dans `freeswitch/conf/vars.xml` (souvent `host.docker.internal`). Le **WebSocket SIP** va **directement** sur FreeSWITCH : depuis la page en `http://localhost:3000`, JsSIP utilise en général `ws://127.0.0.1:5066` (port **5066/tcp** publié par Docker sur la machine). Si vous ouvrez l’UI via l’IP LAN (`http://192.168.x.x:3000`), le WebSocket vise la même IP sur le port 5066. Surcharges optionnelles côté `web` : `SIP_WS_URL`, ou `SIP_WS_HOST` + `SIP_WS_PORT`.

## Stack

- Node.js (Express) : fichiers statiques + `GET /config`
- FreeSWITCH (image `safarov/freeswitch`, personnalisée par `freeswitch/Dockerfile`)
- JsSIP (WebSocket SIP) + WebRTC

## Démarrage

Prérequis : Docker Desktop ou Docker Engine + Compose.

À la racine du projet :

```bash
docker compose up -d --build
```

Interface : [http://localhost:3000](http://localhost:3000)

## Configuration réseau (important)

1. **`docker-compose.yml`** — section `web` → `environment` :
   - `SIP_SERVER` : doit être **exactement** la même valeur que `domain` dans `freeswitch/conf/vars.xml`.
   - Optionnel : `SIP_WS_URL` (URL WebSocket complète), ou `SIP_WS_HOST` / `SIP_WS_PORT` si le navigateur ne peut pas joindre FreeSWITCH sur l’hôte par défaut.
   - Par défaut : `host.docker.internal` (adapté à Docker Desktop).
   - **Linux** ou si les appels ne sonnent pas : mettez l’**IP LAN de votre PC** (ex. `192.168.1.24`) dans `SIP_SERVER`, puis la même valeur dans `freeswitch/conf/vars.xml` pour `domain`, puis :

   ```bash
   docker compose up -d --build
   ```

2. Ouvrez l’UI avec la même logique d’accès : de préférence `http://<IP_LAN>:3000` si vous avez forcé l’IP dans la config.

## Utilisation

1. Deux onglets ou deux navigateurs sur la même machine (ou deux postes vers le même serveur). **Une extension par onglet** (ex. 1001 et 1002) : deux onglets sur la même extension ne reçoivent qu’un seul enregistrement actif à la fois.
2. Onglet A : extension `1001`, mot de passe `1234`, **Se connecter**.
3. Onglet B : extension `1002`, mot de passe `1234`, **Se connecter**.
4. Depuis A : **Appeler** 1002. B doit voir l’appel entrant puis **Accepter** / **Refuser**.
5. **Muet** coupe le micro local.

## Enregistrements

Fichiers sous `freeswitch/recordings/` (sous-dossier par date), format **`.wav`**.  
Le dialplan enregistre avec `record_session` **associé au bridge** pour éviter des fichiers vides lorsque le second leg n’est pas encore établi.

Variable globale : `recordings_dir=/var/lib/freeswitch/recordings` (alignée sur le volume Docker).

## Ports

| Service        | Port(s)        |
|----------------|----------------|
| Interface web  | 3000/tcp       |
| SIP interne    | 5062/tcp+udp   |
| SIP WebSocket  | 5066/tcp       |
| RTP            | 16384–16484/udp |

## Diagnostic appels entrants (FreeSWITCH)

```bash
docker exec freeswitch fs_cli -x "show registrations"
docker exec freeswitch fs_cli -x "sofia status profile internal"
```

Logs SIP détaillés (temporaire) : `docker exec freeswitch fs_cli -x "sofia log level all 9"`.

**Interprétation** : sur l’onglet qui **compose**, `newRTCSession` avec `Direction: outgoing` est normal. Sur l’onglet **destinataire** (1002), vous devez voir `incoming` et `!!! APPEL ENTRANT DETECTE !!!`. Si le destinataire ne log rien, FreeSWITCH n’envoie pas l’INVITE sur son WebSocket (registre / domaine / routage).

## Notes

- Mot de passe SIP en clair pour les tests locaux uniquement.
- Pas de `network_mode: host` dans ce dépôt (peu portable sous Windows) ; la méthode `SIP_SERVER` + `domain` alignés remplace cette approche pour la plupart des cas.
- Pour du MP3, convertir après coup : `ffmpeg -i fichier.wav fichier.mp3`.

Arrêt :

```bash
docker compose down
```
