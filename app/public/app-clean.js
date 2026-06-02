// ── Références DOM ───────────────────────────────────────────────────────────

const registerBtn   = document.getElementById("registerBtn");
const registerState = document.getElementById("registerState");
const callBtn       = document.getElementById("callBtn");
const hangupBtn     = document.getElementById("hangupBtn");
const muteBtn       = document.getElementById("muteBtn");
const acceptBtn     = document.getElementById("acceptBtn");
const rejectBtn     = document.getElementById("rejectBtn");
const callState     = document.getElementById("callState");
const remoteAudio   = document.getElementById("remoteAudio");

// Connexion — recherche "qui êtes-vous"
const meSearchInput = document.getElementById("meSearch");
const meResults     = document.getElementById("meResults");
const meLabel       = document.getElementById("meLabel");
const meUserId      = document.getElementById("meUserId");

// Appel — recherche de la cible
const targetSearchInput = document.getElementById("targetSearch");
const targetResults     = document.getElementById("targetResults");
const targetLabel       = document.getElementById("targetLabel");
const targetExt         = document.getElementById("targetExt");

// Inscription
const newNameInput  = document.getElementById("newName");
const signupBtn     = document.getElementById("signupBtn");
const signupState   = document.getElementById("signupState");

// ── État global ──────────────────────────────────────────────────────────────

let ua;
let currentSession;
let pendingIncomingSession;
let isMuted = false;

let sipHost         = "host.docker.internal";
let sipWsUrlOverride = "";
let sipWsHost       = "127.0.0.1";
let sipWsPort       = "5066";

let ringtoneContext;
let ringtoneOscillator;
let ringtoneGain;
let ringtoneInterval;

// ── Debug ────────────────────────────────────────────────────────────────────

const DEBUG_CALLS = true;
const debugPanel  = document.getElementById("debugPanel");

function debugLog(event, payload) {
  if (!DEBUG_CALLS) return;
  const ts = new Date().toISOString();
  if (payload === undefined) console.log(`[CALL][${ts}] ${event}`);
  else console.log(`[CALL][${ts}] ${event}`, payload);
}

function showDebug(msg, level = "info") {
  const ts  = new Date().toLocaleTimeString();
  const col = level === "error" ? "#f66" : level === "warn" ? "#fa0" : "#8f8";
  console.log(`[DBG][${ts}] ${msg}`);
  if (!debugPanel) return;
  const div = document.createElement("div");
  div.style.color = col;
  div.textContent = `[${ts}] ${msg}`;
  debugPanel.insertBefore(div, debugPanel.firstChild);
  while (debugPanel.children.length > 30) debugPanel.removeChild(debugPanel.lastChild);
}

// ── Vérification JsSIP ───────────────────────────────────────────────────────

if (!window.JsSIP) {
  registerState.textContent = "Erreur: librairie SIP indisponible";
  callState.textContent     = "Impossible de charger JsSIP";
  registerBtn.disabled      = true;
}

// ── Chargement config SIP ────────────────────────────────────────────────────

async function loadSipConfig() {
  debugLog("loadSipConfig.start");
  const res = await fetch("/config");
  if (!res.ok) throw new Error("config");
  const cfg = await res.json();
  const fromServer = cfg.sipServer && String(cfg.sipServer).trim();
  const pageHost   = window.location.hostname;

  if (fromServer) sipHost = fromServer;
  else if (pageHost && pageHost !== "localhost" && pageHost !== "127.0.0.1") sipHost = pageHost;
  else sipHost = "host.docker.internal";

  sipWsPort = cfg.sipWsPort != null && String(cfg.sipWsPort).trim()
    ? String(cfg.sipWsPort).trim() : "5066";

  const full = cfg.sipWsUrl && String(cfg.sipWsUrl).trim();
  if (full) {
    sipWsUrlOverride = full;
  } else {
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
  // Sur HTTPS : WSS via le chemin /ws (même hôte, port 443)
  if (window.location.protocol === "https:") {
    return `wss://${window.location.hostname}/ws`;
  }
  return `ws://${sipWsHost}:${sipWsPort}`;
}

// ── Boutons ──────────────────────────────────────────────────────────────────

function updateButtons() {
  const connected  = registerState.textContent.includes("Connecté");
  const inCall     = !!currentSession;
  const hasIncoming = !!pendingIncomingSession;
  const hasTarget  = !!targetExt.value;

  callBtn.disabled   = !connected || inCall || hasIncoming || !hasTarget;
  hangupBtn.disabled = !(inCall || hasIncoming);
  muteBtn.disabled   = !inCall;
  acceptBtn.disabled = !hasIncoming;
  rejectBtn.disabled = !hasIncoming;
  debugLog("ui.buttons", { connected, inCall, hasIncoming, hasTarget });
}

// ── WebRTC ───────────────────────────────────────────────────────────────────

function getPeerConnectionConfig() {
  return {
    pcConfig: {
      iceServers: [
        {
          urls: "turn:187.127.86.27:3478?transport=udp",
          username:   "calls",
          credential: "callsturn2024"
        }
      ],
      iceTransportPolicy: "all",
      iceCandidatePoolSize: 2
    },
    mediaConstraints:     { audio: true, video: false },
    rtcOfferConstraints:  { offerToReceiveAudio: 1, offerToReceiveVideo: 0 }
  };
}

// ── Sonnerie ─────────────────────────────────────────────────────────────────

function ensureRingtoneContext() {
  if (!window.AudioContext && !window.webkitAudioContext) return null;
  if (!ringtoneContext) {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    ringtoneContext = new AudioCtx();
  }
  return ringtoneContext;
}

function stopIncomingRingtone() {
  if (ringtoneInterval) { clearInterval(ringtoneInterval); ringtoneInterval = null; }
  if (ringtoneGain && ringtoneContext)
    ringtoneGain.gain.setValueAtTime(0, ringtoneContext.currentTime);
}

async function startIncomingRingtone() {
  const ctx = ensureRingtoneContext();
  if (!ctx) return;
  try { if (ctx.state === "suspended") await ctx.resume(); } catch { return; }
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

// ── Audio distant ─────────────────────────────────────────────────────────────

function attachRemoteAudioTrack(session) {
  let disconnectTimer   = null;
  let mediaConnectedOnce = false;

  const teardownCallUi = (message) => {
    if (currentSession !== session) return;
    stopIncomingRingtone();
    session.__callEstablished = false;
    callState.textContent     = message;
    currentSession            = null;
    pendingIncomingSession    = null;
    remoteAudio.srcObject     = null;
    updateButtons();
  };

  const bindConnectionWatch = (pc) => {
    // Log each gathered local ICE candidate
    pc.addEventListener("icecandidate", (e) => {
      if (e.candidate) {
        const c = e.candidate;
        showDebug(`local cand: ${c.type} ${c.address}:${c.port} ${c.protocol}`, "info");
      } else {
        showDebug("ICE gathering done", "info");
        // Log remote SDP candidates once gathering is complete
        const rd = pc.remoteDescription;
        if (rd && rd.sdp) {
          const cands = rd.sdp.match(/a=candidate:[^\r\n]+/g) || [];
          if (cands.length === 0) {
            showDebug("remote SDP: aucun candidat ICE!", "error");
          } else {
            cands.slice(0, 6).forEach(c => {
              const parts = c.replace("a=candidate:", "").split(" ");
              showDebug(`remote cand: ${parts[7]} ${parts[4]}:${parts[5]} ${parts[2]}`, "warn");
            });
          }
        }
      }
    });

    const checkState = () => {
      const state = pc.connectionState || pc.iceConnectionState;
      const lvl   = (state === "failed" || state === "closed") ? "error"
                  : (state === "connected" || state === "completed") ? "info" : "warn";
      showDebug(`ICE/conn: ${state} (ice=${pc.iceConnectionState})`, lvl);
      debugLog("webrtc.state", {
        state, connectionState: pc.connectionState,
        iceConnectionState: pc.iceConnectionState,
        mediaConnectedOnce, callEstablished: session.__callEstablished === true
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
            if (currentSession === session) {
              callState.textContent = "Media interrompu…";
              try { session.terminate(); } catch (_) {}
            }
          }, 4000);
        }
        return;
      }
      if (state === "failed" || state === "closed") {
        debugLog("webrtc.media.failed", { state, willLetSipDecide: true });
        if (disconnectTimer) { clearTimeout(disconnectTimer); disconnectTimer = null; }
        // Fallback: if the SIP BYE from the remote side doesn't arrive within
        // 3 s (e.g. Kamailio routing issue), terminate the session ourselves.
        if (currentSession === session) {
          setTimeout(() => {
            if (currentSession === session) {
              try {
                session.terminate();
              } catch (_) {}
            }
          }, 3000);
        }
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

// ── Événements de session ────────────────────────────────────────────────────

function callerName(session) {
  const dn = session.remote_identity?.display_name;
  const ext = session.remote_identity?.uri?.user;
  return dn && dn.trim() ? dn.trim() : (ext || "inconnu");
}

function bindSessionEvents(session) {
  if (session.__eventsBound) return;
  session.__eventsBound    = true;
  session.__callEstablished = false;

  currentSession         = session;
  pendingIncomingSession = null;
  isMuted                = false;
  muteBtn.textContent    = "Muet";
  updateButtons();
  attachRemoteAudioTrack(session);

  session.on("progress", () => {
    debugLog("sip.progress", { direction: session.direction });
    if (session.direction === "outgoing" && !session.__callEstablished && currentSession === session)
      callState.textContent = `${callerName(session)} en sonnerie…`;
  });

  session.on("accepted", () => {
    debugLog("sip.accepted");
    stopIncomingRingtone();
    if (!currentSession || currentSession === session) currentSession = session;
    session.__callEstablished = true;
    callState.textContent = "Appel en cours";
    updateButtons();
  });

  session.on("confirmed", () => {
    debugLog("sip.confirmed");
    if (!currentSession || currentSession === session) currentSession = session;
    session.__callEstablished = true;
    callState.textContent = "Appel en cours";
    updateButtons();
  });

  session.on("ended", (event) => {
    const cause = event?.cause || "";
    debugLog("sip.ended", { cause });
    showDebug(`[session] ended — ${cause || "no cause"}`, "warn");
    stopIncomingRingtone();
    session.__callEstablished = false;
    callState.textContent     = cause ? `Appel terminé (${cause})` : "Appel terminé";
    currentSession            = null;
    pendingIncomingSession    = null;
    remoteAudio.srcObject     = null;
    updateButtons();
  });

  session.on("failed", (event) => {
    const cause = event?.cause || "inconnu";
    debugLog("sip.failed", { cause });
    showDebug(`[session] failed — ${cause}`, "error");
    stopIncomingRingtone();
    session.__callEstablished = false;
    callState.textContent = ["Canceled", "Rejected", "Terminated", "Bye"].includes(cause)
      ? `Appel terminé (${cause})` : `Échec appel : ${cause}`;
    currentSession         = null;
    pendingIncomingSession = null;
    remoteAudio.srcObject  = null;
    updateButtons();
  });
}

function bindIncomingSessionEvents(session) {
  const cleanup = (msg, ev) => {
    // If bindSessionEvents already claimed this session, let it handle cleanup
    if (session.__eventsBound) return;
    const cause = ev?.cause || "";
    showDebug(`[incoming] ${msg}${cause ? " — " + cause : ""}`, cause ? "warn" : "info");
    stopIncomingRingtone();
    if (currentSession === session) {
      currentSession = null; remoteAudio.srcObject = null;
    }
    if (pendingIncomingSession === session) pendingIncomingSession = null;
    callState.textContent = cause ? `${msg} (${cause})` : msg;
    updateButtons();
  };
  session.on("ended",  (ev) => cleanup("Appel terminé", ev));
  session.on("failed", (ev) => cleanup("Appel entrant annulé", ev));
}

// ── Autocomplete générique ───────────────────────────────────────────────────

// valueKey : "id" pour récupérer l'ID base de données (connexion SIP),
//             "ext" pour récupérer l'extension SIP (appel sortant)
function makeSearchInput({ inputEl, resultsEl, labelEl, hiddenEl, valueKey = "id", onSelect }) {
  let timer;

  inputEl.addEventListener("input", () => {
    clearTimeout(timer);
    hiddenEl.value      = "";
    labelEl.textContent = "";
    const q = inputEl.value.trim();
    if (q.length < 1) { resultsEl.hidden = true; resultsEl.innerHTML = ""; return; }
    timer = setTimeout(async () => {
      try {
        const res = await fetch(`/api/users?q=${encodeURIComponent(q)}&limit=10`);
        const { users } = await res.json();
        if (!users || !users.length) {
          resultsEl.innerHTML = `<div class="search-no-result">Aucun résultat pour « ${q} »</div>`;
        } else {
          resultsEl.innerHTML = users.map(u =>
            `<div class="search-result-item" data-id="${u.id}" data-ext="${u.extension}" data-name="${u.display_name}">
               ${u.display_name}
             </div>`
          ).join("");
        }
        resultsEl.hidden = false;
      } catch { resultsEl.hidden = true; }
    }, 280);
  });

  resultsEl.addEventListener("click", (e) => {
    const item = e.target.closest(".search-result-item");
    if (!item) return;
    // Stocker la valeur correcte selon l'usage :
    //   "id"  → ID base de données (pour POST /api/users/session)
    //   "ext" → extension SIP      (pour sip:XXXX@domain)
    hiddenEl.value      = item.dataset[valueKey];
    labelEl.textContent = item.dataset.name || item.textContent.trim();
    inputEl.value       = "";
    resultsEl.hidden    = true;
    onSelect && onSelect(item.dataset);
  });

  // Fermer si on clique ailleurs
  document.addEventListener("click", (e) => {
    if (!inputEl.contains(e.target) && !resultsEl.contains(e.target))
      resultsEl.hidden = true;
  });
}

// Initialiser les deux champs de recherche
makeSearchInput({
  inputEl:  meSearchInput,
  resultsEl: meResults,
  labelEl:  meLabel,
  hiddenEl: meUserId,
  valueKey: "id",    // ID base de données → POST /api/users/session { user_id }
  onSelect: () => {
    registerBtn.disabled = false;
  }
});

makeSearchInput({
  inputEl:  targetSearchInput,
  resultsEl: targetResults,
  labelEl:  targetLabel,
  hiddenEl: targetExt,
  valueKey: "ext",   // Extension SIP → sip:XXXX@domain
  onSelect: () => updateButtons()
});

// ── Connexion SIP (transparente pour l'utilisateur) ──────────────────────────

registerBtn.addEventListener("click", async () => {
  const userId = meUserId.value;
  if (!userId) return;

  registerBtn.disabled      = true;
  registerState.textContent = "Récupération des credentials…";

  try {
    // 1. Demander les credentials SIP au serveur (jamais affichés dans l'UI)
    const sessionRes = await fetch("/api/users/session", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ user_id: userId })
    });
    if (!sessionRes.ok) {
      const err = await sessionRes.json().catch(() => ({}));
      registerState.textContent = `Erreur : ${err.error || sessionRes.statusText}`;
      registerBtn.disabled = false;
      return;
    }
    const { extension, sip_password, display_name } = await sessionRes.json();

    // 2. Charger la config SIP depuis le serveur
    await loadSipConfig();
    const wsUrl = buildSipWebSocketUrl();

    // 3. Démarrer JsSIP — le mot de passe SIP est passé directement, jamais affiché
    if (ua) ua.stop();
    const socket     = new JsSIP.WebSocketInterface(wsUrl);
    const contactUri = `sip:${extension}@${sipHost};transport=ws`;

    ua = new JsSIP.UA({
      sockets:     [socket],
      uri:         `sip:${extension}@${sipHost}`,
      contact_uri: contactUri,
      password:    sip_password,
      register:    true,
      session_timers: false,
      register_expires: 600,
      connection_recovery_min_interval: 2,
      connection_recovery_max_interval: 30,
      // Give the callee up to 2 minutes to answer before JsSIP auto-sends 480
      no_answer_timeout: 120
    });

    ua.on("registered", async () => {
      debugLog("ua.registered");
      registerState.textContent = `Connecté (${display_name})`;
      callState.textContent     = "Prêt à appeler";
      registerBtn.disabled      = true;
      updateButtons();

      // Pré-demander la permission micro maintenant (avant tout appel entrant)
      // pour éviter que getUserMedia échoue en plein appel.
      showDebug("Test accès micro…");
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
        stream.getTracks().forEach(t => t.stop());
        showDebug("Micro OK — prêt pour les appels");
      } catch (err) {
        showDebug(`MICRO ERREUR: ${err.name}: ${err.message}`, "error");
        callState.textContent = `Micro indisponible (${err.name}) — les appels audio ne fonctionneront pas`;
      }

      // Demander la permission pour les notifications de navigateur
      if ("Notification" in window && Notification.permission === "default") {
        Notification.requestPermission().catch(() => {});
      }
    });

    ua.on("unregistered", () => {
      debugLog("ua.unregistered");
      registerState.textContent = "Déconnecté";
      registerBtn.disabled      = !meUserId.value;
      updateButtons();
    });

    ua.on("registrationFailed", (event) => {
      debugLog("ua.registrationFailed", { cause: event?.cause });
      registerState.textContent = `Échec connexion : ${event.cause || "inconnu"}`;
      registerBtn.disabled      = false;
      updateButtons();
    });

    ua.on("newRTCSession", (data) => {
      const { session } = data;
      debugLog("ua.newRTCSession", {
        direction: session.direction,
        remote:    session.remote_identity?.uri?.toString?.()
      });

      if (session.direction === "incoming") {
        if (currentSession || pendingIncomingSession) {
          if (pendingIncomingSession === session) return;
          session.terminate({ status_code: 486, reason_phrase: "Busy Here" });
          return;
        }
        pendingIncomingSession = session;
        bindIncomingSessionEvents(session);
        const callerStr = callerName(session);
        showDebug(`Appel entrant de ${callerStr}`);
        callState.textContent = `Appel entrant de ${callerStr} — Accepter ou Refuser`;
        startIncomingRingtone();
        updateButtons();

        // Notification navigateur (visible même si l'onglet n'est pas au premier plan)
        if ("Notification" in window && Notification.permission === "granted") {
          try {
            new Notification(`Appel entrant de ${callerStr}`, {
              body: "Cliquez sur Accepter dans l'application",
              tag:  "incoming-call"
            });
          } catch (_) {}
        }
        return;
      }

      // Appel sortant
      if ((currentSession && currentSession !== session) || pendingIncomingSession) {
        session.terminate({ status_code: 603, reason_phrase: "Decline" });
        return;
      }
      bindSessionEvents(session);
    });

    ua.start();
    registerState.textContent = "Connexion en cours…";

  } catch (err) {
    registerState.textContent = `Erreur : ${err.message}`;
    registerBtn.disabled = false;
  }
});

// ── Appel sortant ─────────────────────────────────────────────────────────────

callBtn.addEventListener("click", () => {
  if (!ua || currentSession || pendingIncomingSession || !targetExt.value) return;
  const ext  = targetExt.value;
  const name = targetLabel.textContent || ext;
  debugLog("action.call.click", { to: ext });
  const session = ua.call(`sip:${ext}@${sipHost}`, getPeerConnectionConfig());
  bindSessionEvents(session);
  callState.textContent = `Appel vers ${name}…`;
});

// ── Raccrocher ────────────────────────────────────────────────────────────────

hangupBtn.addEventListener("click", () => {
  debugLog("action.hangup.click");
  if (currentSession) {
    stopIncomingRingtone();
    currentSession.terminate();
    return;
  }
  if (pendingIncomingSession) {
    stopIncomingRingtone();
    pendingIncomingSession.terminate({ status_code: 486, reason_phrase: "Busy Here" });
    pendingIncomingSession = null;
    callState.textContent  = "Appel entrant refusé";
    updateButtons();
  }
});

// ── Accepter ──────────────────────────────────────────────────────────────────

acceptBtn.addEventListener("click", async () => {
  if (!pendingIncomingSession) return;
  debugLog("action.accept.click");
  const session      = pendingIncomingSession;
  stopIncomingRingtone();
  pendingIncomingSession = null;
  updateButtons();

  // Vérifier l'accès micro avant de répondre pour obtenir un message d'erreur clair
  showDebug("Accès micro avant réponse…");
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
    stream.getTracks().forEach(t => t.stop());
    showDebug("Micro OK, réponse SIP…");
  } catch (err) {
    showDebug(`Micro ERREUR lors de l'acceptation: ${err.name}: ${err.message}`, "error");
    callState.textContent = `Micro indisponible (${err.name}) — appel annulé`;
    try { session.terminate({ status_code: 486, reason_phrase: "Busy Here" }); } catch (_) {}
    return;
  }

  session.answer(getPeerConnectionConfig());
  bindSessionEvents(session);
  callState.textContent = "Connexion…";
});

// ── Refuser ───────────────────────────────────────────────────────────────────

rejectBtn.addEventListener("click", () => {
  if (!pendingIncomingSession) return;
  debugLog("action.reject.click");
  stopIncomingRingtone();
  pendingIncomingSession.terminate({ status_code: 486, reason_phrase: "Busy Here" });
  pendingIncomingSession = null;
  callState.textContent  = "Appel refusé";
  updateButtons();
});

// ── Muet ──────────────────────────────────────────────────────────────────────

muteBtn.addEventListener("click", () => {
  if (!currentSession) return;
  debugLog("action.mute.toggle", { mutedBefore: isMuted });
  if (!isMuted) {
    currentSession.mute({ audio: true });
    muteBtn.textContent   = "Activer micro";
    callState.textContent = "Micro coupé";
  } else {
    currentSession.unmute({ audio: true });
    muteBtn.textContent   = "Muet";
    callState.textContent = "Micro actif";
  }
  isMuted = !isMuted;
});

// ── Inscription ───────────────────────────────────────────────────────────────

signupBtn.addEventListener("click", async () => {
  const name = newNameInput.value.trim();
  if (!name) { signupState.textContent = "Entrez votre nom."; return; }
  signupBtn.disabled      = true;
  signupState.textContent = "Création en cours…";

  try {
    const res  = await fetch("/api/users/register", {
      method:  "POST",
      headers: { "Content-Type": "application/json" },
      body:    JSON.stringify({ display_name: name })
    });
    const data = await res.json();
    if (!res.ok) {
      signupState.textContent = `Erreur : ${data.error}`;
    } else {
      signupState.textContent = `✓ Compte créé ! Recherchez « ${data.display_name} » pour vous connecter.`;
      newNameInput.value = "";
    }
  } catch (err) {
    signupState.textContent = `Erreur réseau : ${err.message}`;
  } finally {
    signupBtn.disabled = false;
  }
});

// ── Init ──────────────────────────────────────────────────────────────────────

updateButtons();
