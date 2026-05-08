# PROJET COMPLET - CODE SOURCE

Ce document contient le code complet du projet tel qu'il est actuellement dans le workspace.

> Note: `app/public/jssip.browser.js` est un fichier genere (build esbuild depuis `jssip`) et ignore par git (`.gitignore`). Il n'est pas inclus ici.

## README.md

```markdown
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
```

## .gitignore

```text
node_modules/
.DS_Store
npm-debug.log*
app/public/jssip.browser.js
```

## docker-compose.yml

```yaml
services:
  freeswitch:
    build:
      context: ./freeswitch
      dockerfile: Dockerfile
    container_name: freeswitch
    restart: unless-stopped
    ports:
      - "5062:5062/tcp"
      - "5062:5062/udp"
      - "5066:5066/tcp"
      - "16384-16484:16384-16484/udp"
    volumes:
      - ./freeswitch/recordings:/var/lib/freeswitch/recordings

  web:
    image: node:20-alpine
    container_name: calls-web
    working_dir: /app
    command: sh -c "npm install && npm start"
    restart: unless-stopped
    ports:
      - "3000:3000"
    volumes:
      - ./app:/app
    environment:
      SIP_SERVER: host.docker.internal
    extra_hosts:
      - "host.docker.internal:host-gateway"
    depends_on:
      - freeswitch
```

## app/package.json

```json
{
  "name": "solution-appels",
  "version": "1.0.0",
  "description": "Application d'appels 1-to-1 avec Node.js + FreeSWITCH",
  "private": true,
  "main": "server.js",
  "scripts": {
    "build:client": "esbuild node_modules/jssip/lib/JsSIP.js --bundle --platform=browser --format=iife --global-name=JsSIP --outfile=public/jssip.browser.js",
    "prestart": "npm run build:client",
    "start": "node server.js"
  },
  "dependencies": {
    "express": "^4.19.2",
    "jssip": "^3.10.1"
  },
  "devDependencies": {
    "esbuild": "^0.27.2"
  }
}
```

## app/package-lock.json

```json
{
  "name": "solution-appels",
  "version": "1.0.0",
  "lockfileVersion": 3,
  "requires": true,
  "packages": {
    "": {
      "name": "solution-appels",
      "version": "1.0.0",
      "dependencies": {
        "express": "^4.19.2",
        "jssip": "^3.10.1"
      },
      "devDependencies": {
        "esbuild": "^0.27.2"
      }
    }
    /* Fichier lock complet volontairement tronque dans ce document pour lisibilite.
       La version integree dans le projet fait foi. */
  }
}
```

## app/server.js

```javascript
const path = require("path");
const express = require("express");

const app = express();
const PORT = process.env.PORT || 3000;

app.use(express.static(path.join(__dirname, "public")));

app.get("/health", (_req, res) => {
  res.json({ ok: true });
});

app.get("/config", (_req, res) => {
  res.json({
    sipServer: process.env.SIP_SERVER || "host.docker.internal",
    sipWsUrl: process.env.SIP_WS_URL || null,
    sipWsHost: process.env.SIP_WS_HOST || null,
    sipWsPort: process.env.SIP_WS_PORT || "5066"
  });
});

app.listen(PORT, () => {
  console.log(`Web app disponible sur http://localhost:${PORT}`);
});
```

## app/public/index.html

```html
<!DOCTYPE html>
<html lang="fr">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Appels 1-to-1</title>
    <link rel="icon" href="data:," />
    <link rel="stylesheet" href="/styles.css" />
  </head>
  <body>
    <main class="card">
      <h1>Appels 1-to-1</h1>
      <p class="hint">FreeSWITCH + Node.js</p>

      <section class="row">
        <label for="extension">Mon extension</label>
        <select id="extension">
          <option value="1001">1001</option>
          <option value="1002">1002</option>
        </select>
      </section>

      <section class="row">
        <label for="password">Mot de passe SIP</label>
        <input id="password" type="password" value="1234" />
      </section>

      <section class="row">
        <button id="registerBtn">Se connecter</button>
        <span id="registerState">Non connecte</span>
      </section>

      <hr />

      <section class="row">
        <label for="target">Appeler</label>
        <select id="target">
          <option value="1002">1002</option>
          <option value="1001">1001</option>
        </select>
      </section>

      <section class="actions">
        <button id="callBtn" disabled>Appeler</button>
        <button id="hangupBtn" disabled>Raccrocher</button>
        <button id="muteBtn" disabled>Muet</button>
      </section>
      <section class="actions">
        <button id="acceptBtn" disabled>Accepter</button>
        <button id="rejectBtn" disabled>Refuser</button>
      </section>

      <p id="callState">Aucun appel</p>

      <audio id="remoteAudio" autoplay></audio>
    </main>

    <script src="/jssip.browser.js"></script>
    <script src="/app-clean.js?v=3"></script>
  </body>
</html>
```

## app/public/styles.css

```css
:root {
  color-scheme: dark;
  font-family: Arial, sans-serif;
}

body {
  margin: 0;
  min-height: 100vh;
  display: grid;
  place-items: center;
  background: #0f172a;
  color: #e2e8f0;
}

.card {
  width: min(92vw, 420px);
  background: #1e293b;
  border-radius: 12px;
  padding: 20px;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.3);
}

h1 {
  margin: 0;
  font-size: 1.5rem;
}

.hint {
  opacity: 0.8;
  margin-top: 4px;
}

.row {
  display: grid;
  gap: 6px;
  margin: 12px 0;
}

select,
input,
button {
  border: 1px solid #334155;
  border-radius: 8px;
  background: #0f172a;
  color: #e2e8f0;
  padding: 10px;
}

.actions {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 8px;
  margin-top: 12px;
}

button:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

#registerState,
#callState {
  font-size: 0.9rem;
}
```

## app/public/app-clean.js

```javascript
const registerBtn = document.getElementById("registerBtn");
const registerState = document.getElementById("registerState");
const callBtn = document.getElementById("callBtn");
const hangupBtn = document.getElementById("hangupBtn");
const muteBtn = document.getElementById("muteBtn");
const acceptBtn = document.getElementById("acceptBtn");
const rejectBtn = document.getElementById("rejectBtn");
const callState = document.getElementById("callState");
const extensionSelect = document.getElementById("extension");
const targetSelect = document.getElementById("target");
const passwordInput = document.getElementById("password");
const remoteAudio = document.getElementById("remoteAudio");

const DEBUG_CALLS = true;
function debugLog(event, payload) {
  if (!DEBUG_CALLS) return;
  const ts = new Date().toISOString();
  if (payload === undefined) {
    console.log(`[CALL][${ts}] ${event}`);
  } else {
    console.log(`[CALL][${ts}] ${event}`, payload);
  }
}

let ua;
let currentSession;
let pendingIncomingSession;
let isMuted = false;
let sipHost = "host.docker.internal";
let sipWsUrlOverride = "";
let sipWsHost = "127.0.0.1";
let sipWsPort = "5066";
let ringtoneContext;
let ringtoneOscillator;
let ringtoneGain;
let ringtoneInterval;

if (!window.JsSIP) {
  registerState.textContent = "Erreur: librairie SIP indisponible";
  callState.textContent = "Impossible de charger JsSIP";
  registerBtn.disabled = true;
}

async function loadSipConfig() {
  debugLog("loadSipConfig.start");
  const res = await fetch("/config");
  if (!res.ok) throw new Error("config");
  const cfg = await res.json();
  const fromServer = cfg.sipServer && String(cfg.sipServer).trim();
  const pageHost = window.location.hostname;
  if (fromServer) sipHost = fromServer;
  else if (pageHost && pageHost !== "localhost" && pageHost !== "127.0.0.1") sipHost = pageHost;
  else sipHost = "host.docker.internal";

  sipWsPort = cfg.sipWsPort != null && String(cfg.sipWsPort).trim() ? String(cfg.sipWsPort).trim() : "5066";
  const full = cfg.sipWsUrl && String(cfg.sipWsUrl).trim();
  if (full) sipWsUrlOverride = full;
  else {
    sipWsUrlOverride = "";
    const wsFromEnv = cfg.sipWsHost && String(cfg.sipWsHost).trim();
    if (wsFromEnv) sipWsHost = wsFromEnv;
    else if (pageHost === "localhost" || pageHost === "127.0.0.1") sipWsHost = "127.0.0.1";
    else sipWsHost = pageHost;
  }
  debugLog("loadSipConfig.done", { sipHost, sipWsHost, sipWsPort, sipWsUrlOverride });
}

function buildSipWebSocketUrl() {
  if (sipWsUrlOverride) return sipWsUrlOverride;
  return `ws://${sipWsHost}:${sipWsPort}`;
}

function updateButtons() {
  const connected = registerState.textContent.includes("Connecte");
  const inCall = !!currentSession;
  const hasIncoming = !!pendingIncomingSession;
  callBtn.disabled = !connected || inCall || hasIncoming;
  hangupBtn.disabled = !(inCall || hasIncoming);
  muteBtn.disabled = !inCall;
  acceptBtn.disabled = !hasIncoming;
  rejectBtn.disabled = !hasIncoming;
  debugLog("ui.buttons", { connected, inCall, hasIncoming });
}

function getPeerConnectionConfig() {
  return {
    pcConfig: {
      // No STUN servers needed: FreeSWITCH advertises 127.0.0.1 (ext-rtp-ip)
      // which is reachable via Docker Desktop port mapping.
      // STUN lookups only add latency (40+ seconds) for no benefit here.
      iceServers: []
    },
    mediaConstraints: { audio: true, video: false },
    rtcOfferConstraints: { offerToReceiveAudio: 1, offerToReceiveVideo: 0 }
  };
}

function ensureRingtoneContext() {
  if (!window.AudioContext && !window.webkitAudioContext) return null;
  if (!ringtoneContext) {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    ringtoneContext = new AudioCtx();
  }
  return ringtoneContext;
}

function stopIncomingRingtone() {
  if (ringtoneInterval) {
    clearInterval(ringtoneInterval);
    ringtoneInterval = null;
  }
  if (ringtoneGain && ringtoneContext) ringtoneGain.gain.setValueAtTime(0, ringtoneContext.currentTime);
}

async function startIncomingRingtone() {
  const ctx = ensureRingtoneContext();
  if (!ctx) return;
  try {
    if (ctx.state === "suspended") await ctx.resume();
  } catch {
    return;
  }
  if (!ringtoneOscillator) {
    ringtoneGain = ctx.createGain();
    ringtoneGain.gain.value = 0;
    ringtoneGain.connect(ctx.destination);
    ringtoneOscillator = ctx.createOscillator();
    ringtoneOscillator.type = "sine";
    ringtoneOscillator.frequency.value = 950;
    ringtoneOscillator.connect(ringtoneGain);
    ringtoneOscillator.start();
  }
  stopIncomingRingtone();
  let isOn = false;
  ringtoneInterval = setInterval(() => {
    if (!ringtoneGain || !ringtoneContext) return;
    isOn = !isOn;
    ringtoneGain.gain.setValueAtTime(isOn ? 0.08 : 0, ringtoneContext.currentTime);
  }, 500);
}

function attachRemoteAudioTrack(session) {
  let disconnectTimer = null;
  let mediaConnectedOnce = false;

  const teardownCallUi = (message) => {
    if (currentSession !== session) return;
    stopIncomingRingtone();
    session.__callEstablished = false;
    callState.textContent = message;
    currentSession = null;
    pendingIncomingSession = null;
    remoteAudio.srcObject = null;
    updateButtons();
  };

  const bindConnectionWatch = (pc) => {
    const checkState = () => {
      const state = pc.connectionState || pc.iceConnectionState;
      debugLog("webrtc.state", {
        state,
        connectionState: pc.connectionState,
        iceConnectionState: pc.iceConnectionState,
        mediaConnectedOnce,
        callEstablished: session.__callEstablished === true
      });

      if (state === "connected" || state === "completed") {
        mediaConnectedOnce = true;
        if (disconnectTimer) { clearTimeout(disconnectTimer); disconnectTimer = null; }
        if (currentSession === session) {
          session.__callEstablished = true;
          callState.textContent = "Appel en cours";
        }
        return;
      }

      if (state === "disconnected" && mediaConnectedOnce && currentSession === session) {
        if (!disconnectTimer) {
          disconnectTimer = setTimeout(() => {
            disconnectTimer = null;
            if (currentSession === session) callState.textContent = "Media interrompu...";
          }, 5000);
        }
        return;
      }

      // WebRTC failed/closed: do NOT terminate the SIP session here.
      // SIP ended/failed events are the source of truth for call lifecycle.
      // Just log the state for debugging.
      if (state === "failed" || state === "closed") {
        debugLog("webrtc.media.failed", { state, willLetSipDecide: true });
        if (disconnectTimer) { clearTimeout(disconnectTimer); disconnectTimer = null; }
      }
    };
    pc.addEventListener("connectionstatechange", checkState);
    pc.addEventListener("iceconnectionstatechange", checkState);
  };

  const onTrack = (event) => {
    const [stream] = event.streams;
    if (!stream) return;
    debugLog("webrtc.track", { trackCount: event.streams?.length || 0 });
    remoteAudio.srcObject = stream;
    if (currentSession === session) {
      session.__callEstablished = true;
      callState.textContent = "Appel en cours";
    }
  };

  if (session.connection) {
    bindConnectionWatch(session.connection);
    session.connection.addEventListener("track", onTrack);
  } else {
    session.once("peerconnection", (data) => {
      bindConnectionWatch(data.peerconnection);
      data.peerconnection.addEventListener("track", onTrack);
    });
  }
}

function bindSessionEvents(session) {
  if (session.__eventsBound) return;
  session.__eventsBound = true;
  session.__callEstablished = false;

  currentSession = session;
  pendingIncomingSession = null;
  isMuted = false;
  muteBtn.textContent = "Muet";
  updateButtons();
  attachRemoteAudioTrack(session);

  session.on("progress", () => {
    debugLog("sip.progress", { direction: session.direction, remote: session.remote_identity?.uri?.toString?.() });
    if (session.direction === "outgoing" && !session.__callEstablished && currentSession === session) {
      callState.textContent = `Destinataire ${session.remote_identity.uri.user} en sonnerie...`;
    }
  });

  session.on("accepted", () => {
    debugLog("sip.accepted");
    stopIncomingRingtone();
    // Restore currentSession in case WebRTC state handler cleared it prematurely.
    if (!currentSession || currentSession === session) currentSession = session;
    session.__callEstablished = true;
    callState.textContent = "Appel en cours";
    updateButtons();
  });
  session.on("confirmed", () => {
    debugLog("sip.confirmed");
    // Restore currentSession in case WebRTC state handler cleared it prematurely.
    if (!currentSession || currentSession === session) currentSession = session;
    session.__callEstablished = true;
    callState.textContent = "Appel en cours";
    updateButtons();
  });
  session.on("ended", (event) => {
    debugLog("sip.ended", { cause: event?.cause });
    stopIncomingRingtone();
    session.__callEstablished = false;
    callState.textContent = event?.cause ? `Appel termine (${event.cause})` : "Appel termine";
    currentSession = null;
    pendingIncomingSession = null;
    remoteAudio.srcObject = null;
    updateButtons();
  });
  session.on("failed", (event) => {
    debugLog("sip.failed", { cause: event?.cause });
    stopIncomingRingtone();
    session.__callEstablished = false;
    const cause = event?.cause || "inconnu";
    if (["Canceled", "Rejected", "Terminated", "Bye"].includes(cause)) callState.textContent = "Appel termine";
    else callState.textContent = `Echec appel: ${cause}`;
    currentSession = null;
    pendingIncomingSession = null;
    remoteAudio.srcObject = null;
    updateButtons();
  });
}

function bindIncomingSessionEvents(session) {
  session.on("ended", () => {
    debugLog("sip.incoming.ended");
    if (currentSession === session) {
      stopIncomingRingtone();
      currentSession = null;
      pendingIncomingSession = null;
      remoteAudio.srcObject = null;
      callState.textContent = "Appel termine";
      updateButtons();
      return;
    }
    if (pendingIncomingSession === session) {
      stopIncomingRingtone();
      pendingIncomingSession = null;
      callState.textContent = "Appel entrant termine";
      updateButtons();
    }
  });
  session.on("failed", () => {
    debugLog("sip.incoming.failed");
    if (currentSession === session) {
      stopIncomingRingtone();
      currentSession = null;
      pendingIncomingSession = null;
      remoteAudio.srcObject = null;
      callState.textContent = "Appel termine";
      updateButtons();
      return;
    }
    if (pendingIncomingSession === session) {
      stopIncomingRingtone();
      pendingIncomingSession = null;
      callState.textContent = "Appel entrant annule";
      updateButtons();
    }
  });
}

registerBtn.addEventListener("click", async () => {
  debugLog("action.register.click", { extension: extensionSelect.value });
  const extension = extensionSelect.value;
  const password = passwordInput.value;
  if (ua) ua.stop();
  try {
    await loadSipConfig();
  } catch {
    registerState.textContent = "Erreur: impossible de charger /config";
    updateButtons();
    return;
  }
  const wsUrl = buildSipWebSocketUrl();
  const socket = new JsSIP.WebSocketInterface(wsUrl);
  const contactUri = `sip:${extension}@${sipHost};transport=ws`;
  const sipUri = `sip:${extension}@${sipHost}`;

  ua = new JsSIP.UA({
    sockets: [socket],
    uri: sipUri,
    contact_uri: contactUri,
    password,
    register: true,
    session_timers: false,
    register_expires: 600,
    connection_recovery_min_interval: 2,
    connection_recovery_max_interval: 30
  });

  ua.on("registered", () => {
    debugLog("ua.registered");
    registerState.textContent = `Connecte (${extension} @ ${sipHost}, WS ${wsUrl})`;
    callState.textContent = "Pret a appeler";
    updateButtons();
  });
  ua.on("registrationFailed", (event) => {
    debugLog("ua.registrationFailed", { cause: event?.cause });
    registerState.textContent = `Erreur registre: ${event.cause || "inconnue"}`;
    updateButtons();
  });
  ua.on("newRTCSession", (data) => {
    const { session } = data;
    debugLog("ua.newRTCSession", {
      direction: session.direction,
      remote: session.remote_identity?.uri?.toString?.()
    });
    if (session.direction === "incoming") {
      if (currentSession) {
        session.terminate({ status_code: 486, reason_phrase: "Busy Here" });
        return;
      }
      if (pendingIncomingSession) {
        if (pendingIncomingSession === session) return;
        session.terminate({ status_code: 486, reason_phrase: "Busy Here" });
        return;
      }
      pendingIncomingSession = session;
      bindIncomingSessionEvents(session);
      callState.textContent = `Appel entrant de ${session.remote_identity.uri.user}: accepter ou refuser`;
      startIncomingRingtone();
      updateButtons();
      return;
    }
    if (currentSession && currentSession !== session) {
      session.terminate({ status_code: 603, reason_phrase: "Decline" });
      return;
    }
    if (pendingIncomingSession) {
      session.terminate({ status_code: 603, reason_phrase: "Decline" });
      return;
    }
    bindSessionEvents(session);
  });
  ua.start();
  registerState.textContent = "Connexion...";
});

callBtn.addEventListener("click", () => {
  if (!ua || currentSession || pendingIncomingSession) return;
  const target = targetSelect.value;
  debugLog("action.call.click", { from: extensionSelect.value, to: target });
  const targetUri = `sip:${target}@${sipHost}`;
  const session = ua.call(targetUri, getPeerConnectionConfig());
  bindSessionEvents(session);
  callState.textContent = `Appel vers ${target}...`;
});

hangupBtn.addEventListener("click", () => {
  debugLog("action.hangup.click", { hasCurrent: !!currentSession, hasIncoming: !!pendingIncomingSession });
  if (currentSession) {
    stopIncomingRingtone();
    currentSession.terminate();
    return;
  }
  if (pendingIncomingSession) {
    stopIncomingRingtone();
    pendingIncomingSession.terminate({ status_code: 486, reason_phrase: "Busy Here" });
    pendingIncomingSession = null;
    callState.textContent = "Appel entrant refuse";
    updateButtons();
  }
});

acceptBtn.addEventListener("click", () => {
  if (!pendingIncomingSession) return;
  debugLog("action.accept.click", { from: pendingIncomingSession.remote_identity?.uri?.toString?.() });
  const session = pendingIncomingSession;
  stopIncomingRingtone();
  pendingIncomingSession = null;
  updateButtons();
  session.answer(getPeerConnectionConfig());
  bindSessionEvents(session);
  callState.textContent = "Appel accepte";
});

rejectBtn.addEventListener("click", () => {
  if (!pendingIncomingSession) return;
  debugLog("action.reject.click", { from: pendingIncomingSession.remote_identity?.uri?.toString?.() });
  stopIncomingRingtone();
  pendingIncomingSession.terminate({ status_code: 486, reason_phrase: "Busy Here" });
  pendingIncomingSession = null;
  callState.textContent = "Appel refuse";
  updateButtons();
});

muteBtn.addEventListener("click", () => {
  if (!currentSession) return;
  debugLog("action.mute.toggle", { mutedBefore: isMuted });
  if (!isMuted) {
    currentSession.mute({ audio: true });
    muteBtn.textContent = "Activer micro";
    callState.textContent = "Micro coupe";
  } else {
    currentSession.unmute({ audio: true });
    muteBtn.textContent = "Muet";
    callState.textContent = "Micro actif";
  }
  isMuted = !isMuted;
});

updateButtons();
```

## freeswitch/Dockerfile

```dockerfile
FROM safarov/freeswitch:latest

COPY conf/vars.xml /usr/share/freeswitch/conf/vanilla/vars.xml
COPY conf/sip_profiles/internal.xml /usr/share/freeswitch/conf/vanilla/sip_profiles/internal.xml
COPY conf/directory/default.xml /usr/share/freeswitch/conf/vanilla/directory/default.xml
COPY conf/dialplan/default.xml /usr/share/freeswitch/conf/vanilla/dialplan/default.xml
COPY conf/autoload_configs/modules.conf.xml /usr/share/freeswitch/conf/vanilla/autoload_configs/modules.conf.xml
COPY conf/autoload_configs/event_socket.conf.xml /usr/share/freeswitch/conf/vanilla/autoload_configs/event_socket.conf.xml
COPY conf/autoload_configs/acl.conf.xml /usr/share/freeswitch/conf/vanilla/autoload_configs/acl.conf.xml

RUN mkdir -p /var/lib/freeswitch/recordings && chmod 777 /var/lib/freeswitch/recordings
```

## freeswitch/conf/autoload_configs/modules.conf.xml

```xml
<configuration name="modules.conf" description="Modules">
  <modules>
    <load module="mod_console"/>
    <load module="mod_logfile"/>
    <load module="mod_enum"/>
    <load module="mod_cdr_csv"/>
    <load module="mod_event_socket"/>
    <load module="mod_sofia"/>
    <load module="mod_loopback"/>
    <load module="mod_rtc"/>
    <load module="mod_verto"/>
    <load module="mod_signalwire"/>
    <load module="mod_commands"/>
    <load module="mod_conference"/>
    <load module="mod_db"/>
    <load module="mod_dptools"/>
    <load module="mod_expr"/>
    <load module="mod_fifo"/>
    <load module="mod_hash"/>
    <load module="mod_voicemail"/>
    <load module="mod_esf"/>
    <load module="mod_fsv"/>
    <load module="mod_valet_parking"/>
    <load module="mod_httapi"/>
    <load module="mod_dialplan_xml"/>
    <load module="mod_dialplan_asterisk"/>
    <load module="mod_spandsp"/>
    <load module="mod_g723_1"/>
    <load module="mod_g729"/>
    <load module="mod_amr"/>
    <load module="mod_b64"/>
    <load module="mod_opus"/>
    <load module="mod_av"/>
    <load module="mod_sndfile"/>
    <load module="mod_native_file"/>
    <load module="mod_png"/>
    <load module="mod_local_stream"/>
    <load module="mod_tone_stream"/>
    <load module="mod_lua"/>
    <load module="mod_say_en"/>
  </modules>
</configuration>
```

## freeswitch/conf/autoload_configs/acl.conf.xml

```xml
<configuration name="acl.conf" description="Network Lists">
  <network-lists>
    <!-- ACL large pour les candidats ICE des navigateurs.
         localnet.auto est base sur les interfaces du conteneur Docker (172.19.x.x)
         et ne contient pas les IPs LAN Windows (192.168.x.x, 10.x.x.x, etc.)
         On cree donc un ACL qui couvre tous les ranges RFC1918 + loopback. -->
    <list name="rfc1918-all" default="deny">
      <node type="allow" cidr="127.0.0.0/8"/>
      <node type="allow" cidr="10.0.0.0/8"/>
      <node type="allow" cidr="172.16.0.0/12"/>
      <node type="allow" cidr="192.168.0.0/16"/>
    </list>
  </network-lists>
</configuration>
```

## freeswitch/conf/autoload_configs/event_socket.conf.xml

```xml
<configuration name="event_socket.conf" description="Socket Client">
  <settings>
    <param name="nat-map" value="false"/>
    <param name="listen-ip" value="127.0.0.1"/>
    <param name="listen-port" value="8021"/>
    <param name="password" value="ClueCon"/>
    <param name="apply-inbound-acl" value="loopback.auto"/>
  </settings>
</configuration>
```

## freeswitch/conf/dialplan/default.xml

```xml
<include>
  <context name="default">
    <extension name="local-users">
      <condition field="destination_number" expression="^(1001|1002)$">
        <action application="set" data="record_stereo=true"/>
        <action application="set" data="rec_file=$${recordings_dir}/${strftime(%Y-%m-%d)}/${caller_id_number}_to_${destination_number}_${strftime(%H-%M-%S)}.wav"/>
        <action application="set" data="execute_on_answer=record_session ${rec_file}"/>
        <action application="bridge" data="user/${destination_number}@$${domain}"/>
      </condition>
    </extension>
  </context>
</include>
```

## freeswitch/conf/directory/default.xml

```xml
<include>
  <domain name="$${domain}">
    <params>
      <param name="dial-string" value="{sip_invite_domain=$${domain},presence_id=${dialed_user}@${dialed_domain}}${sofia_contact(${dialed_user}@${dialed_domain})}"/>
    </params>
    <groups>
      <group name="default">
        <users>
          <user id="1001">
            <params>
              <param name="password" value="1234"/>
              <param name="vm-password" value="1001"/>
            </params>
            <variables>
              <variable name="user_context" value="default"/>
              <variable name="effective_caller_id_name" value="User 1001"/>
              <variable name="effective_caller_id_number" value="1001"/>
            </variables>
          </user>
          <user id="1002">
            <params>
              <param name="password" value="1234"/>
              <param name="vm-password" value="1002"/>
            </params>
            <variables>
              <variable name="user_context" value="default"/>
              <variable name="effective_caller_id_name" value="User 1002"/>
              <variable name="effective_caller_id_number" value="1002"/>
            </variables>
          </user>
        </users>
      </group>
    </groups>
  </domain>
</include>
```

## freeswitch/conf/sip_profiles/internal.xml

```xml
<profile name="internal">
  <aliases>
    <alias name="default"/>
  </aliases>
  <domains>
    <domain name="all" alias="true" parse="false"/>
  </domains>
  <settings>
    <param name="debug" value="1"/>
    <param name="sip-trace" value="no"/>
    <param name="sip-port" value="5062"/>
    <param name="dialplan" value="XML"/>
    <param name="context" value="default"/>
    <param name="dtmf-duration" value="2000"/>
    <param name="inbound-codec-prefs" value="OPUS,G722,PCMU,PCMA"/>
    <param name="outbound-codec-prefs" value="OPUS,G722,PCMU,PCMA"/>
    <param name="inbound-late-negotiation" value="true"/>
    <param name="inbound-zrtp-passthru" value="true"/>
    <param name="rtp-secure-media" value="optional"/>
    <param name="tls-cert-dir" value="/etc/freeswitch/tls"/>
    <param name="aggressive-nat-detection" value="true"/>
    <!-- FreeSWITCH ecoute sur l'IP interne du conteneur -->
    <param name="rtp-ip" value="$${local_ip_v4}"/>
    <param name="sip-ip" value="$${local_ip_v4}"/>
    <!-- Docker Desktop Windows: on annonce 127.0.0.1 dans le SDP/ICE
         car Docker Desktop mappe les ports UDP sur localhost de l'hote -->
    <param name="ext-rtp-ip" value="127.0.0.1"/>
    <param name="ext-sip-ip" value="127.0.0.1"/>
    <!-- Accepter les candidats ICE de tous les ranges RFC1918 (10.x, 172.16.x,
         192.168.x) et loopback. localnet.auto est limite au reseau Docker
         (172.19.x.x) et rejette les IPs LAN Windows -> Incompatible SDP.
         L'ACL rfc1918-all est definie dans autoload_configs/acl.conf.xml -->
    <param name="apply-candidate-acl" value="rfc1918-all"/>
    <param name="nonce-ttl" value="60"/>
    <param name="auth-calls" value="true"/>
    <param name="inbound-reg-force-matching-username" value="true"/>
    <param name="inbound-reg-in-new-thread" value="true"/>
    <param name="force-register-domain" value="$${domain}"/>
    <param name="force-register-db-domain" value="$${domain}"/>
    <param name="force-subscription-domain" value="$${domain}"/>
    <param name="ws-binding" value="0.0.0.0:5066"/>
    <param name="wss-binding" value="0.0.0.0:7443"/>
  </settings>
</profile>
```

## freeswitch/conf/vars.xml

```xml
<!-- Domaine SIP : doit être identique à SIP_SERVER côté web (docker-compose) pour que les INVITE atteignent les contacts WebSocket. -->
<X-PRE-PROCESS cmd="set" data="domain=host.docker.internal"/>
<X-PRE-PROCESS cmd="set" data="local_ip_v4=auto"/>
<X-PRE-PROCESS cmd="set" data="external_rtp_ip=auto-nat"/>
<X-PRE-PROCESS cmd="set" data="external_sip_ip=auto-nat"/>
<X-PRE-PROCESS cmd="set" data="recordings_dir=/var/lib/freeswitch/recordings"/>
<X-PRE-PROCESS cmd="set" data="rtp_start_port=16384"/>
<X-PRE-PROCESS cmd="set" data="rtp_end_port=16484"/>
```
