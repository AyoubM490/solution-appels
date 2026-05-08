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
