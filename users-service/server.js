const express    = require("express");
const crypto     = require("crypto");
const { Pool }   = require("pg");
const { createClient } = require("redis");
const promClient = require("prom-client");

// ── Prometheus ───────────────────────────────────────────────────────────────

const registry = new promClient.Registry();
promClient.collectDefaultMetrics({ register: registry, prefix: "calls_node_" });

// Métriques métier
const httpRequestsTotal = new promClient.Counter({
  name: "calls_http_requests_total",
  help: "Nombre total de requêtes HTTP",
  labelNames: ["method", "route", "status"],
  registers: [registry],
});

const httpRequestDuration = new promClient.Histogram({
  name: "calls_http_request_duration_seconds",
  help: "Durée des requêtes HTTP en secondes",
  labelNames: ["method", "route"],
  buckets: [0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5],
  registers: [registry],
});

const usersTotal = new promClient.Gauge({
  name: "calls_users_total",
  help: "Nombre d'utilisateurs inscrits et activés",
  registers: [registry],
});

const extensionsAvailable = new promClient.Gauge({
  name: "calls_extensions_available",
  help: "Extensions libres restantes dans le pool",
  registers: [registry],
});

const registrationAttempts = new promClient.Counter({
  name: "calls_registration_attempts_total",
  help: "Tentatives d'inscription (succès + erreurs)",
  labelNames: ["status"],
  registers: [registry],
});

const sessionRequests = new promClient.Counter({
  name: "calls_session_requests_total",
  help: "Requêtes de session SIP (connexions utilisateurs)",
  labelNames: ["status"],
  registers: [registry],
});

// Middleware de mesure des requêtes HTTP
function metricsMiddleware(req, res, next) {
  const end = httpRequestDuration.startTimer({ method: req.method, route: req.path });
  res.on("finish", () => {
    httpRequestsTotal.inc({ method: req.method, route: req.path, status: res.statusCode });
    end();
  });
  next();
}

// Rafraîchir les jauges toutes les 30 s (sans bloquer le démarrage)
async function refreshGauges() {
  try {
    const [usersRes, poolRes] = await Promise.all([
      db.query("SELECT count(*) FROM users WHERE enabled = true"),
      db.query("SELECT count(*) FROM extension_pool WHERE allocated = false"),
    ]);
    usersTotal.set(parseInt(usersRes.rows[0].count, 10));
    extensionsAvailable.set(parseInt(poolRes.rows[0].count, 10));
  } catch { /* silencieux au démarrage si la DB n'est pas prête */ }
}

// ── Configuration ────────────────────────────────────────────────────────────

const PORT       = process.env.PORT        || 3001;
const SIP_DOMAIN = process.env.SIP_DOMAIN  || "host.docker.internal";

// Clé AES-256 (32 octets) dérivée de la variable d'env ENCRYPTION_KEY
// En production, utiliser une vraie clé aléatoire via un secret manager.
const ENC_KEY = crypto.scryptSync(
  process.env.ENCRYPTION_KEY || "dev-insecure-key-change-in-prod",
  "calls-app-salt",
  32
);

if (!process.env.ENCRYPTION_KEY) {
  console.warn("[WARN] ENCRYPTION_KEY non définie — clé de dev utilisée, NE PAS utiliser en production");
}

// ── Redis (cache mod_xml_curl) ────────────────────────────────────────────────

const REDIS_URL      = process.env.REDIS_URL || "redis://redis:6379";
const XML_CACHE_TTL  = parseInt(process.env.XML_CACHE_TTL || "300"); // secondes

const redisClient = createClient({ url: REDIS_URL });
redisClient.on("error", err => console.warn("[Redis] Erreur :", err.message));

async function connectRedis(maxAttempts = 10, delayMs = 2000) {
  for (let i = 1; i <= maxAttempts; i++) {
    try {
      await redisClient.connect();
      console.log("[Redis] Connecté à", REDIS_URL);
      return;
    } catch (err) {
      console.log(`[Redis] Tentative ${i}/${maxAttempts} échouée : ${err.message}`);
      if (i === maxAttempts) {
        console.warn("[Redis] Cache désactivé — lookups FreeSWITCH en direct sur PostgreSQL");
        return;
      }
      await new Promise(r => setTimeout(r, delayMs));
    }
  }
}

// ── Base de données ──────────────────────────────────────────────────────────

const db = new Pool({
  host:     process.env.PGHOST     || "postgres",
  port:     parseInt(process.env.PGPORT || "5432"),
  database: process.env.PGDATABASE || "calls",
  user:     process.env.PGUSER     || "calls",
  password: process.env.PGPASSWORD || "calls_secret",
});

// Retry de connexion au démarrage (postgres peut être plus lent que ce service)
async function waitForDb(maxAttempts = 15, delayMs = 2000) {
  for (let i = 1; i <= maxAttempts; i++) {
    try {
      await db.query("SELECT 1");
      console.log("[DB] Connecté à PostgreSQL");
      return;
    } catch (err) {
      console.log(`[DB] Tentative ${i}/${maxAttempts} échouée : ${err.message}`);
      if (i === maxAttempts) throw err;
      await new Promise(r => setTimeout(r, delayMs));
    }
  }
}

// ── Crypto : AES-256-GCM ─────────────────────────────────────────────────────

const IV_LEN      = 12;
const AUTH_TAG_LEN = 16;

function encrypt(plaintext) {
  const iv     = crypto.randomBytes(IV_LEN);
  const cipher = crypto.createCipheriv("aes-256-gcm", ENC_KEY, iv);
  const enc    = Buffer.concat([cipher.update(plaintext, "utf8"), cipher.final()]);
  const tag    = cipher.getAuthTag();
  return Buffer.concat([iv, tag, enc]).toString("hex");
}

function decrypt(hex) {
  const buf     = Buffer.from(hex, "hex");
  const iv      = buf.subarray(0, IV_LEN);
  const tag     = buf.subarray(IV_LEN, IV_LEN + AUTH_TAG_LEN);
  const enc     = buf.subarray(IV_LEN + AUTH_TAG_LEN);
  const decipher = crypto.createDecipheriv("aes-256-gcm", ENC_KEY, iv);
  decipher.setAuthTag(tag);
  return Buffer.concat([decipher.update(enc), decipher.final()]).toString("utf8");
}

// ── HA1 SIP Digest (RFC 3261) ────────────────────────────────────────────────

function computeHA1(extension, domain, password) {
  return crypto.createHash("md5")
    .update(`${extension}:${domain}:${password}`)
    .digest("hex");
}

// ── Allocateur d'extension (atomique, sans race condition) ───────────────────

async function allocateExtension() {
  const result = await db.query(`
    UPDATE extension_pool
    SET    allocated = true, allocated_at = NOW()
    WHERE  extension = (
      SELECT extension FROM extension_pool
      WHERE  allocated = false
      ORDER  BY extension
      LIMIT  1
      FOR UPDATE SKIP LOCKED
    )
    RETURNING extension
  `);
  if (!result.rows.length) throw new Error("Pool d'extensions épuisé");
  return result.rows[0].extension;
}

// ── XML FreeSWITCH ───────────────────────────────────────────────────────────

function buildNotFoundXml() {
  return `<?xml version="1.0" encoding="UTF-8"?>
<document type="freeswitch/xml">
  <section name="result">
    <result status="not found"/>
  </section>
</document>`;
}

function buildUserXml(user, domain) {
  // Les \${...} sont des variables FreeSWITCH (pas des template literals JS)
  const dialString =
    `{sip_invite_domain=${domain},presence_id=\${dialed_user}@\${dialed_domain}}` +
    `\${sofia_contact(\${dialed_user}@\${dialed_domain})}`;

  return `<?xml version="1.0" encoding="UTF-8"?>
<document type="freeswitch/xml">
  <section name="directory">
    <domain name="${domain}">
      <params>
        <param name="dial-string" value="${dialString}"/>
      </params>
      <groups>
        <group name="default">
          <users>
            <user id="${user.extension}">
              <params>
                <param name="a1-hash" value="${user.ha1_hash}"/>
              </params>
              <variables>
                <variable name="user_context"               value="default"/>
                <variable name="effective_caller_id_name"   value="${user.display_name}"/>
                <variable name="effective_caller_id_number" value="${user.extension}"/>
              </variables>
            </user>
          </users>
        </group>
      </groups>
    </domain>
  </section>
</document>`;
}

// ── Serveur Express ──────────────────────────────────────────────────────────

const app = express();
app.use(express.json());
app.use(express.urlencoded({ extended: false })); // pour mod_xml_curl (POST form-encoded)
app.use(metricsMiddleware);

// ── Inscription ──────────────────────────────────────────────────────────────

app.post("/api/users/register", async (req, res) => {
  const displayName = (req.body.display_name || "").trim();
  if (!displayName) return res.status(400).json({ error: "display_name requis" });

  try {
    // 1. Extension libre
    const extension = await allocateExtension();

    // 2. Mot de passe SIP aléatoire (jamais montré à l'utilisateur)
    const sipPassword = crypto.randomBytes(24).toString("base64url");

    // 3. Hash HA1 pour FreeSWITCH
    const ha1Hash = computeHA1(extension, SIP_DOMAIN, sipPassword);

    // 4. Persistance (mot de passe chiffré, jamais en clair)
    await db.query(
      `INSERT INTO users (extension, ha1_hash, sip_password_enc, display_name)
       VALUES ($1, $2, $3, $4)`,
      [extension, ha1Hash, encrypt(sipPassword), displayName]
    );

    // Invalider le cache si une ancienne entrée existait pour cette extension
    if (redisClient.isReady) {
      redisClient.del(`user:xml:${extension}:${SIP_DOMAIN}`).catch(() => {});
    }

    registrationAttempts.inc({ status: "success" });
    console.log(`[register] ${displayName} → extension ${extension}`);
    res.json({ display_name: displayName, extension });

  } catch (err) {
    registrationAttempts.inc({ status: "error" });
    console.error("[register] Erreur :", err.message);
    res.status(500).json({ error: err.message });
  }
});

// ── Recherche d'utilisateurs (autocomplete) ──────────────────────────────────

app.get("/api/users", async (req, res) => {
  const q     = (req.query.q     || "").trim();
  const limit = Math.min(parseInt(req.query.limit || "10"), 50);

  try {
    let rows;
    if (q.length === 0) {
      // Sans terme de recherche : retourner les 50 premiers utilisateurs
      const result = await db.query(
        `SELECT id, extension, display_name FROM users
         WHERE enabled = true ORDER BY display_name LIMIT $1`,
        [limit]
      );
      rows = result.rows;
    } else {
      const result = await db.query(
        `SELECT id, extension, display_name FROM users
         WHERE enabled = true AND lower(display_name) LIKE lower($1)
         ORDER BY display_name LIMIT $2`,
        [`%${q}%`, limit]
      );
      rows = result.rows;
    }
    res.json({ users: rows });
  } catch (err) {
    console.error("[search] Erreur :", err.message);
    res.status(500).json({ error: err.message });
  }
});

// ── Session SIP (retourne les credentials pour JsSIP) ────────────────────────

app.post("/api/users/session", async (req, res) => {
  const userId = req.body.user_id;
  if (!userId) return res.status(400).json({ error: "user_id requis" });

  try {
    const result = await db.query(
      `SELECT extension, sip_password_enc, display_name
       FROM   users WHERE id = $1 AND enabled = true`,
      [userId]
    );
    if (!result.rows.length) return res.status(404).json({ error: "Utilisateur introuvable" });

    const { extension, sip_password_enc, display_name } = result.rows[0];
    const sipPassword = decrypt(sip_password_enc);

    db.query("UPDATE users SET last_seen_at = NOW() WHERE id = $1", [userId]).catch(() => {});

    sessionRequests.inc({ status: "success" });
    res.json({ extension, sip_password: sipPassword, display_name });

  } catch (err) {
    sessionRequests.inc({ status: "error" });
    console.error("[session] Erreur :", err.message);
    res.status(500).json({ error: err.message });
  }
});

// ── Endpoint mod_xml_curl (appelé par FreeSWITCH lors d'un REGISTER) ─────────
// FreeSWITCH envoie un POST application/x-www-form-urlencoded avec :
//   section=directory, user=<extension>, domain=<domain>, ...

app.post("/api/users/xml", async (req, res) => {
  const { section, user: extension, domain } = req.body;

  if (section !== "directory" || !extension) {
    return res.type("text/xml").send(buildNotFoundXml());
  }

  const effectiveDomain = domain || SIP_DOMAIN;
  const cacheKey = `user:xml:${extension}:${effectiveDomain}`;

  try {
    // 1. Tentative cache Redis
    if (redisClient.isReady) {
      const cached = await redisClient.get(cacheKey);
      if (cached) {
        return res.type("text/xml").send(cached);
      }
    }

    // 2. Fallback PostgreSQL
    const result = await db.query(
      "SELECT extension, ha1_hash, display_name FROM users WHERE extension = $1 AND enabled = true",
      [extension]
    );

    if (!result.rows.length) {
      return res.type("text/xml").send(buildNotFoundXml());
    }

    const xml = buildUserXml(result.rows[0], effectiveDomain);

    // 3. Mettre en cache (TTL 5 min)
    if (redisClient.isReady) {
      redisClient.setEx(cacheKey, XML_CACHE_TTL, xml).catch(() => {});
    }

    res.type("text/xml").send(xml);

  } catch (err) {
    console.error("[xml_curl] Erreur :", err.message);
    res.type("text/xml").send(buildNotFoundXml());
  }
});

// ── Health ───────────────────────────────────────────────────────────────────

app.get("/health", async (_req, res) => {
  try {
    await db.query("SELECT 1");
    res.json({ ok: true });
  } catch {
    res.status(503).json({ ok: false });
  }
});

// ── Métriques Prometheus (/metrics) ──────────────────────────────────────────

app.get("/metrics", async (_req, res) => {
  await refreshGauges();
  res.set("Content-Type", registry.contentType);
  res.end(await registry.metrics());
});

// ── Démarrage ────────────────────────────────────────────────────────────────

Promise.all([waitForDb(), connectRedis()])
  .then(() => {
    // Rafraîchir les jauges toutes les 30 s
    setInterval(refreshGauges, 30_000);

    app.listen(PORT, () => {
      console.log(`[users-service] Écoute sur http://0.0.0.0:${PORT}`);
      console.log(`[users-service] SIP domain : ${SIP_DOMAIN}`);
      console.log(`[users-service] Redis : ${redisClient.isReady ? "actif" : "désactivé"}`);
      console.log(`[users-service] Métriques Prometheus : http://0.0.0.0:${PORT}/metrics`);
    });
  })
  .catch(err => {
    console.error("[FATAL] Impossible de se connecter à PostgreSQL :", err.message);
    process.exit(1);
  });
