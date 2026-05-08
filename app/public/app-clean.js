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
