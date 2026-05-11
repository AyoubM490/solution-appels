const express = require("express");
const crypto  = require("crypto");
const { Pool } = require("pg");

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

    console.log(`[register] ${displayName} → extension ${extension}`);
    res.json({ display_name: displayName, extension });

  } catch (err) {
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

    // Mettre à jour last_seen_at
    db.query("UPDATE users SET last_seen_at = NOW() WHERE id = $1", [userId]).catch(() => {});

    res.json({ extension, sip_password: sipPassword, display_name });

  } catch (err) {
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

  try {
    const result = await db.query(
      "SELECT extension, ha1_hash, display_name FROM users WHERE extension = $1 AND enabled = true",
      [extension]
    );

    if (!result.rows.length) {
      return res.type("text/xml").send(buildNotFoundXml());
    }

    const effectiveDomain = domain || SIP_DOMAIN;
    res.type("text/xml").send(buildUserXml(result.rows[0], effectiveDomain));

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

// ── Démarrage ────────────────────────────────────────────────────────────────

waitForDb()
  .then(() => {
    app.listen(PORT, () => {
      console.log(`[users-service] Écoute sur http://0.0.0.0:${PORT}`);
      console.log(`[users-service] SIP domain : ${SIP_DOMAIN}`);
    });
  })
  .catch(err => {
    console.error("[FATAL] Impossible de se connecter à PostgreSQL :", err.message);
    process.exit(1);
  });
