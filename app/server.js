const path    = require("path");
const express = require("express");

const app  = express();
const PORT = process.env.PORT || 3000;
const USERS_SERVICE = process.env.USERS_SERVICE_URL || "http://users-service:3001";

app.use(express.static(path.join(__dirname, "public")));
app.use(express.json());

app.get("/health", (_req, res) => res.json({ ok: true }));

app.get("/config", (_req, res) => {
  res.json({
    sipServer: process.env.SIP_SERVER || "host.docker.internal",
    sipWsUrl:  process.env.SIP_WS_URL  || null,
    sipWsHost: process.env.SIP_WS_HOST || null,
    sipWsPort: process.env.SIP_WS_PORT || "5066"
  });
});

// ── Proxy /api/* → users-service ─────────────────────────────────────────────
// Le navigateur appelle /api/* sur ce serveur (port 3000).
// Ce serveur relaie la requête vers users-service (réseau interne Docker).
app.use("/api", async (req, res) => {
  const qs  = req.originalUrl.includes("?")
    ? req.originalUrl.slice(req.originalUrl.indexOf("?"))
    : "";
  const upstreamUrl = `${USERS_SERVICE}/api${req.path}${qs}`;

  try {
    const opts = {
      method:  req.method,
      headers: { "content-type": "application/json" }
    };
    if (["POST", "PUT", "PATCH"].includes(req.method) && req.body) {
      opts.body = JSON.stringify(req.body);
    }

    const upstream = await fetch(upstreamUrl, opts);
    const text     = await upstream.text();

    res
      .status(upstream.status)
      .set("content-type", upstream.headers.get("content-type") || "application/json")
      .send(text);

  } catch (err) {
    console.error(`[proxy] ${req.method} ${upstreamUrl} →`, err.message);
    res.status(502).json({ error: "users-service indisponible", detail: err.message });
  }
});

app.listen(PORT, () => {
  console.log(`Web app disponible sur http://localhost:${PORT}`);
  console.log(`Proxy API → ${USERS_SERVICE}`);
});
