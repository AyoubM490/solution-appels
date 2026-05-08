# Feuille de route — Multi-utilisateurs dynamique à 10 000+ comptes

> **Contexte :** La solution actuelle est un POC 1-to-1 avec 2 extensions statiques (`1001` et `1002`)
> codées en dur dans 3 fichiers. L'objectif est de supporter **plus de 10 000 utilisateurs simultanés**
> sans aucune valeur hardcodée et sans redémarrage lors de l'ajout de nouveaux comptes.

---

## Contrainte de volume retenue

| Indicateur | Valeur cible |
|---|---|
| Utilisateurs inscrits | **> 10 000** |
| Appels simultanés estimés (10 % actifs) | **~1 000 à 2 000** |
| Enregistrements SIP simultanés | **> 10 000** |
| Extensions disponibles | **10 000 à 999 999** (plage dynamique) |
| Disponibilité cible | **99,9 %** (< 9 h/an de downtime) |

> **Impact immédiat sur l'architecture :** Un seul FreeSWITCH supporte ~150 appels simultanés.
> À 10 000 utilisateurs avec 10–20 % de taux d'activité simultanée, il faut **10 à 15 instances**
> FreeSWITCH, un proxy SIP cluster, et un registrar distribué.

---

## 1. Ce qui est codé en dur aujourd'hui (blocages)

| Fichier | Problème | Conséquence à 10 000+ users |
|---|---|---|
| `freeswitch/conf/directory/default.xml` | 2 utilisateurs XML statiques | Impossible — FreeSWITCH devrait charger un XML de 10 000+ lignes à chaque redémarrage |
| `freeswitch/conf/dialplan/default.xml` | `expression="^(1001\|1002)$"` | Bloque toutes les extensions hors 1001/1002 |
| `app/public/index.html` | `<select>` avec 1001 et 1002 | Un select de 10 000 options est inutilisable |
| `app/public/app-clean.js` | Mot de passe `1234` en dur | Brèche de sécurité critique en production |
| `freeswitch/conf/vars.xml` | `rtp_end_port=16484` (100 ports = 50 appels max) | Saturation dès le 51ème appel |
| `docker-compose.yml` | 1 seul conteneur FreeSWITCH | Plafond physique ~150 appels, point unique de défaillance |

---

## 2. Objectif final

- Un nouvel utilisateur s'inscrit → **extension attribuée automatiquement** → disponible immédiatement pour appeler et être appelé, sans toucher à aucun fichier de configuration
- Le système tient la charge à **10 000+ comptes** et **1 000+ appels simultanés** sans dégradation
- Toute panne d'un composant individuel n'interrompt pas le service (pas de SPOF)
- La liste des utilisateurs joignables dans l'interface est **paginée et consultable** (pas un select de 10 000 entrées)

---

## Phase 1 — Débloquer le multi-utilisateurs (semaine 1)

> Prérequis absolu. Rien d'autre ne peut avancer sans cette phase.

---

### Étape 1.1 — Corriger le dialplan
**Durée : 30 min** | **Fichier :** `freeswitch/conf/dialplan/default.xml`

Actuellement :
```xml
<condition field="destination_number" expression="^(1001|1002)$">
```

Remplacer par :
```xml
<!-- Accepte toutes les extensions de 4 à 6 chiffres (1000–999999) -->
<condition field="destination_number" expression="^\d{4,6}$">
```

---

### Étape 1.2 — Ajouter PostgreSQL
**Durée : 1 h** | **Fichier :** `docker-compose.yml` + nouveau `db/init.sql`

```yaml
  postgres:
    image: postgres:16-alpine
    container_name: calls-db
    restart: unless-stopped
    environment:
      POSTGRES_DB: calls
      POSTGRES_USER: calls
      POSTGRES_PASSWORD: calls_secret
    volumes:
      - postgres_data:/var/lib/postgresql/data
      - ./db/init.sql:/docker-entrypoint-initdb.d/init.sql
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U calls"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  postgres_data:
```

Schéma `db/init.sql` — conçu pour tenir 10 000+ utilisateurs dès le départ :

```sql
CREATE TABLE users (
  id               BIGSERIAL PRIMARY KEY,
  extension        VARCHAR(10)  NOT NULL UNIQUE,
  ha1_hash         VARCHAR(32)  NOT NULL,       -- MD5(extension:domain:password)
  display_name     VARCHAR(100),
  email            VARCHAR(255),
  enabled          BOOLEAN DEFAULT true,
  created_at       TIMESTAMP DEFAULT NOW(),
  last_seen_at     TIMESTAMP
);

-- Lookup principal de FreeSWITCH (mod_xml_curl)
CREATE INDEX idx_users_extension ON users(extension);

-- Recherche par nom dans l'UI
CREATE INDEX idx_users_display_name ON users USING gin(to_tsvector('simple', display_name));

-- Pool des extensions libres (géré par le service)
CREATE TABLE extension_pool (
  extension VARCHAR(10) PRIMARY KEY,
  allocated BOOLEAN DEFAULT false,
  allocated_at TIMESTAMP
);

-- Pré-remplir la plage 1000–99999 (99 000 extensions disponibles)
INSERT INTO extension_pool (extension)
SELECT lpad(generate_series(1000, 99999)::text, 0, '0');
```

> La table `extension_pool` permet des allocations concurrentes sans race condition.

---

### Étape 1.3 — Créer le `users-service`
**Durée : 2–3 jours** | **Nouveau dossier :** `users-service/`

#### Principe : l'utilisateur n'a jamais connaissance de son extension ni de son mot de passe SIP

- À l'inscription, le système génère automatiquement une extension libre **et** un mot de passe SIP aléatoire. L'utilisateur entre uniquement son nom d'affichage.
- À la connexion, l'utilisateur tape son nom, sélectionne son profil dans la liste, et clique "Se connecter". Le frontend récupère silencieusement les credentials SIP via l'API et les transmet directement à JsSIP — ils ne sont jamais affichés dans l'interface.

#### Routes exposées

| Méthode | Route | Description |
|---|---|---|
| `POST` | `/api/users/register` | Crée un compte avec juste un nom → extension + mot de passe SIP générés automatiquement |
| `GET` | `/api/users?q=alice&limit=10` | Recherche paginée par nom (pour l'autocomplétion) |
| `POST` | `/api/users/session` | Retourne les credentials SIP pour que JsSIP puisse s'enregistrer |
| `DELETE` | `/api/users/:id` | Supprime le compte et libère l'extension |
| `GET` | `/api/users/xml/:extension` | XML FreeSWITCH pour `mod_xml_curl` |

#### Inscription — extension et mot de passe générés côté serveur

```javascript
// users-service/routes/register.js
const crypto = require('crypto');

app.post('/api/users/register', async (req, res) => {
  const { display_name } = req.body;
  if (!display_name?.trim()) return res.status(400).json({ error: 'Nom requis' });

  // 1. Allouer une extension libre (atomique, sans race condition)
  const extension = await allocateExtension(db);

  // 2. Générer un mot de passe SIP aléatoire (jamais vu par l'utilisateur)
  const sipPassword = crypto.randomBytes(24).toString('base64url'); // ex: "aB3xZ9..."

  // 3. Calculer le hash HA1 pour FreeSWITCH (SIP Digest MD5)
  const domain = process.env.SIP_DOMAIN || 'host.docker.internal';
  const ha1Hash = crypto.createHash('md5')
    .update(`${extension}:${domain}:${sipPassword}`)
    .digest('hex');

  // 4. Persister en base (on stocke ha1_hash ET sip_password chiffré)
  await db.query(
    `INSERT INTO users (extension, display_name, ha1_hash, sip_password_enc)
     VALUES ($1, $2, $3, $4)`,
    [extension, display_name.trim(), ha1Hash, encrypt(sipPassword)]
    // encrypt() = AES-256-GCM avec clé stockée dans les variables d'environnement
  );

  // 5. Retourner uniquement le nom et l'extension affichable (PAS le mot de passe SIP)
  res.json({ display_name: display_name.trim(), extension });
});
```

#### Connexion — credentials SIP récupérés silencieusement

```javascript
// users-service/routes/session.js
app.post('/api/users/session', async (req, res) => {
  const { user_id } = req.body; // ID de l'utilisateur sélectionné dans l'UI

  const result = await db.query(
    'SELECT extension, sip_password_enc FROM users WHERE id = $1 AND enabled = true',
    [user_id]
  );
  if (!result.rows.length) return res.status(404).json({ error: 'Utilisateur introuvable' });

  const { extension, sip_password_enc } = result.rows[0];
  const sipPassword = decrypt(sip_password_enc); // Déchiffrement AES-256-GCM

  // Retourner les credentials SIP — le frontend les utilise immédiatement
  // et ne les stocke JAMAIS dans le DOM ni dans localStorage
  res.json({ extension, sip_password: sipPassword });
});
```

#### Allocation d'extension — atomique, sans race condition

```javascript
// users-service/allocator.js
async function allocateExtension(db) {
  const result = await db.query(`
    UPDATE extension_pool
    SET allocated = true, allocated_at = NOW()
    WHERE extension = (
      SELECT extension FROM extension_pool
      WHERE allocated = false
      ORDER BY extension
      LIMIT 1
      FOR UPDATE SKIP LOCKED    -- évite les conflits lors d'inscriptions simultanées
    )
    RETURNING extension
  `);
  if (!result.rows.length) throw new Error('Pool d\'extensions épuisé');
  return result.rows[0].extension;
}
```

#### Schéma DB mis à jour (ajout de `sip_password_enc`)

```sql
CREATE TABLE users (
  id                BIGSERIAL PRIMARY KEY,
  extension         VARCHAR(10)  NOT NULL UNIQUE,
  ha1_hash          VARCHAR(32)  NOT NULL,         -- MD5(extension:domain:sip_password)
  sip_password_enc  TEXT         NOT NULL,         -- AES-256-GCM chiffré
  display_name      VARCHAR(100) NOT NULL,
  enabled           BOOLEAN DEFAULT true,
  created_at        TIMESTAMP DEFAULT NOW(),
  last_seen_at      TIMESTAMP
);
```

> **Pourquoi stocker `sip_password_enc` en plus du `ha1_hash` ?**
> Le `ha1_hash` suffit à FreeSWITCH pour valider le REGISTER.
> Mais JsSIP (côté navigateur) a besoin du mot de passe en clair pour calculer sa propre réponse Digest.
> Le mot de passe chiffré est déchiffré à la demande côté serveur et transmis au frontend uniquement
> au moment de la connexion, via HTTPS, dans une réponse éphémère jamais mise en cache.

---

### Étape 1.4 — Configurer `mod_xml_curl`
**Durée : 1 jour** | **Nouveau fichier :** `freeswitch/conf/autoload_configs/xml_curl.conf.xml`

FreeSWITCH interroge l'API HTTP à chaque `REGISTER` au lieu de lire le XML statique.

```xml
<configuration name="xml_curl.conf" description="XML Curl">
  <bindings>
    <binding name="directory">
      <param name="gateway-url" value="http://users-service:3001/api/users/xml"/>
      <param name="bindings" value="directory"/>
    </binding>
  </bindings>
</configuration>
```

Activer dans `modules.conf.xml` :
```xml
<load module="mod_xml_curl"/>
```

Réponse attendue du endpoint `/api/users/xml/:extension` :
```xml
<section name="directory">
  <domain name="host.docker.internal">
    <user id="10042">
      <params>
        <param name="a1-hash" value="e3d3b8a1f2c9..."/>  <!-- HA1 pré-calculé -->
      </params>
      <variables>
        <variable name="user_context" value="default"/>
        <variable name="effective_caller_id_name" value="Alice Martin"/>
        <variable name="effective_caller_id_number" value="10042"/>
      </variables>
    </user>
  </domain>
</section>
```

---

### Étape 1.5 — Modifier le frontend
**Durée : 1 jour** | **Fichiers :** `app/public/index.html`, `app/public/app-clean.js`

#### Principe UX

L'utilisateur ne voit ni extension SIP ni mot de passe SIP à aucun moment :

1. **Inscription** : entrer son nom d'affichage → cliquer "Créer mon compte" → c'est tout.
2. **Connexion** : taper son nom dans un champ recherche → sélectionner son profil dans la liste → cliquer "Se connecter" → l'application se connecte automatiquement en SIP en arrière-plan.
3. **Appel sortant** : même principe — taper le nom de la personne à appeler → la sélectionner → appeler.

#### HTML — remplacer les `<select>` statiques

```html
<!-- AVANT (à supprimer) -->
<select id="extension">
  <option value="1001">1001</option>
  <option value="1002">1002</option>
</select>
<input id="password" type="password" value="1234" />

<!-- APRÈS : recherche par nom, aucun champ SIP visible -->
<section class="row">
  <label>Qui êtes-vous ?</label>
  <input id="meSearch"   type="text" placeholder="Tapez votre nom..." autocomplete="off" />
  <div   id="meResults"  class="search-results" hidden></div>
  <input id="meUserId"   type="hidden" />   <!-- ID interne, jamais affiché -->
  <span  id="meLabel"    class="selected-label"></span>
</section>

<section class="row">
  <button id="registerBtn" disabled>Se connecter</button>
  <span   id="registerState">Non connecté</span>
</section>

<hr />

<section class="row">
  <label>Appeler</label>
  <input id="targetSearch"  type="text" placeholder="Tapez le nom à appeler..." autocomplete="off" />
  <div   id="targetResults" class="search-results" hidden></div>
  <input id="targetExt"     type="hidden" />  <!-- Extension cible, jamais affichée -->
  <span  id="targetLabel"   class="selected-label"></span>
</section>

<!-- Formulaire d'inscription (affiché uniquement si l'utilisateur n'existe pas) -->
<section id="signupSection" class="row" hidden>
  <p class="hint">Pas encore de compte ?</p>
  <input id="newName"   type="text" placeholder="Votre nom complet" />
  <button id="signupBtn">Créer mon compte</button>
  <span   id="signupState"></span>
</section>
```

#### JavaScript — flux complet sans mot de passe visible

```javascript
// app/public/app-clean.js — nouveaux blocs à ajouter/remplacer

// ── Helpers recherche ──────────────────────────────────────────────────────

function makeSearchInput({ inputEl, resultsEl, labelEl, hiddenEl, placeholder }) {
  let timer;
  inputEl.addEventListener('input', () => {
    clearTimeout(timer);
    const q = inputEl.value.trim();
    if (q.length < 2) { resultsEl.hidden = true; resultsEl.innerHTML = ''; return; }
    timer = setTimeout(async () => {
      const res = await fetch(`/api/users?q=${encodeURIComponent(q)}&limit=10`);
      const { users } = await res.json();
      if (!users.length) { resultsEl.innerHTML = '<div class="no-result">Aucun résultat</div>'; }
      else {
        resultsEl.innerHTML = users.map(u =>
          `<div class="result-item" data-id="${u.id}" data-ext="${u.extension}">
             ${u.display_name}
           </div>`
        ).join('');
      }
      resultsEl.hidden = false;
    }, 300); // debounce 300 ms
  });

  resultsEl.addEventListener('click', e => {
    const item = e.target.closest('.result-item');
    if (!item) return;
    hiddenEl.value  = item.dataset.id  || item.dataset.ext;
    labelEl.textContent = item.textContent.trim();
    inputEl.value   = '';
    resultsEl.hidden = true;
    inputEl.dispatchEvent(new Event('selected')); // signal aux boutons
  });
}

// Initialiser les deux champs de recherche
makeSearchInput({
  inputEl:   document.getElementById('meSearch'),
  resultsEl: document.getElementById('meResults'),
  labelEl:   document.getElementById('meLabel'),
  hiddenEl:  document.getElementById('meUserId')
});
makeSearchInput({
  inputEl:   document.getElementById('targetSearch'),
  resultsEl: document.getElementById('targetResults'),
  labelEl:   document.getElementById('targetLabel'),
  hiddenEl:  document.getElementById('targetExt')
});

// Activer le bouton "Se connecter" dès qu'un profil est sélectionné
document.getElementById('meSearch').addEventListener('selected', () => {
  document.getElementById('registerBtn').disabled = !document.getElementById('meUserId').value;
});

// ── Connexion SIP transparente ─────────────────────────────────────────────

registerBtn.addEventListener('click', async () => {
  const userId = document.getElementById('meUserId').value;
  if (!userId) return;

  registerState.textContent = 'Récupération des credentials…';

  // 1. Demander les credentials SIP au serveur (jamais affichés dans l'UI)
  const res = await fetch('/api/users/session', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ user_id: userId })
  });
  if (!res.ok) { registerState.textContent = 'Erreur serveur'; return; }

  const { extension, sip_password } = await res.json();
  // ⚠ extension et sip_password sont utilisés immédiatement et jamais stockés
  //    dans le DOM, localStorage, ou sessionStorage.

  // 2. Charger la config SIP (host, port WS)
  await loadSipConfig();
  const wsUrl = buildSipWebSocketUrl();

  // 3. Démarrer JsSIP avec les credentials récupérés — identique à l'actuel
  if (ua) ua.stop();
  const socket     = new JsSIP.WebSocketInterface(wsUrl);
  const contactUri = `sip:${extension}@${sipHost};transport=ws`;

  ua = new JsSIP.UA({
    sockets:   [socket],
    uri:       `sip:${extension}@${sipHost}`,
    contact_uri: contactUri,
    password:  sip_password,   // ← transmis directement à JsSIP, jamais dans le DOM
    register:  true,
    session_timers: false,
    register_expires: 600,
    connection_recovery_min_interval: 2,
    connection_recovery_max_interval: 30
  });

  // 4. Événements UA — identiques à l'actuel
  ua.on('registered', () => {
    registerState.textContent = `Connecté (${document.getElementById('meLabel').textContent})`;
    callState.textContent = 'Prêt à appeler';
    updateButtons();
  });
  ua.on('registrationFailed', e => {
    registerState.textContent = `Échec connexion : ${e.cause}`;
    updateButtons();
  });
  ua.on('newRTCSession', handleNewSession);

  ua.start();
  registerState.textContent = 'Connexion en cours…';
});

// ── Appel sortant ──────────────────────────────────────────────────────────

callBtn.addEventListener('click', () => {
  const targetExt = document.getElementById('targetExt').value;
  if (!ua || !targetExt || currentSession || pendingIncomingSession) return;
  const session = ua.call(`sip:${targetExt}@${sipHost}`, getPeerConnectionConfig());
  bindSessionEvents(session);
  callState.textContent = `Appel vers ${document.getElementById('targetLabel').textContent}…`;
});

// ── Inscription ────────────────────────────────────────────────────────────

signupBtn.addEventListener('click', async () => {
  const name = document.getElementById('newName').value.trim();
  if (!name) return;
  signupState.textContent = 'Création en cours…';
  const res = await fetch('/api/users/register', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ display_name: name })
  });
  const data = await res.json();
  if (!res.ok) { signupState.textContent = `Erreur : ${data.error}`; return; }
  // Afficher uniquement le nom — l'extension SIP reste invisible pour l'utilisateur
  signupState.textContent = `Compte créé ! Recherchez "${data.display_name}" pour vous connecter.`;
  document.getElementById('newName').value = '';
});
```

#### CSS — styles pour les résultats de recherche

```css
.search-results {
  background: #0f172a;
  border: 1px solid #334155;
  border-radius: 8px;
  max-height: 200px;
  overflow-y: auto;
  position: absolute;
  width: 100%;
  z-index: 10;
}
.result-item {
  padding: 10px;
  cursor: pointer;
}
.result-item:hover { background: #1e3a5f; }
.selected-label {
  font-size: 0.85rem;
  color: #94a3b8;
  font-style: italic;
}
.no-result { padding: 10px; color: #64748b; }
```

---

### Étape 1.6 — Supprimer les valeurs statiques
**Durée : 30 min**

1. Vider les balises `<user>` de `freeswitch/conf/directory/default.xml`
2. Garder uniquement la structure `<domain>` + `<params>` de dial-string
3. Supprimer `1001` et `1002` de la table `extension_pool`

---

### Calendrier Phase 1

```
Jour 1  → Étape 1.1 : Dialplan (30 min, sans risque)
          Étape 1.2 : PostgreSQL dans docker-compose (1 h)
Jour 2  → Étape 1.3 : users-service (API REST + allocateur)
Jour 3  → Étape 1.4 : mod_xml_curl + tests REGISTER
Jour 4  → Étape 1.5 : Frontend dynamique (recherche + inscription)
Jour 5  → Étape 1.6 : Nettoyage + tests de non-régression
```

### Checklist de validation Phase 1

| # | Test | Action | Résultat attendu |
|---|---|---|---|
| 1 | Dialplan ouvert | `fs_cli -x "originate user/10100 &echo"` | Pas de `NO_ROUTE` |
| 2 | PostgreSQL | `psql -U calls -c "SELECT count(*) FROM extension_pool"` | 98 999 lignes |
| 3 | Inscription sans mot de passe | `POST /api/users/register {"display_name":"Alice"}` | `{"display_name":"Alice","extension":"1000"}` — pas de mot de passe dans la réponse |
| 4 | Extension auto unique | Inscrire "Bob" immédiatement après | Extension `1001` (ou suivante libre) — jamais `1000` |
| 5 | Session SIP silencieuse | `POST /api/users/session {"user_id":1}` | `{"extension":"1000","sip_password":"..."}` — le mot de passe généré revient |
| 6 | REGISTER SIP | Ouvrir l'UI, taper "Alice", sélectionner, cliquer "Se connecter" | `Connecté (Alice)` — aucune extension ni mot de passe visible |
| 7 | Appel par nom | Taper "Bob" dans le champ appel, sélectionner, appeler | Sonnerie sur le 2ème onglet sans avoir saisi d'extension |
| 8 | Appel réciproque | Bob appelle Alice | Alice voit "Appel entrant de Bob" (display_name, pas l'extension) |
| 9 | Nettoyage | Aucune référence à `1001` ou `1002` dans le code ou la config | `grep -r "1001" app/ freeswitch/` → 0 résultat |

---

## Phase 2 — Infrastructure pour 10 000+ utilisateurs (semaines 2–4)

> Cette phase aborde les limites physiques que la Phase 1 ne résout pas.

---

### 2.1 Redis — Registrar distribué et cache `mod_xml_curl`

**Problème :** À 10 000 utilisateurs, `mod_xml_curl` fait une requête PostgreSQL à chaque `REGISTER`
et à chaque `RE-REGISTER` (toutes les 10 min). Soit potentiellement **1 000 req/min** sur la DB.

**Solution :** Ajouter Redis comme cache devant PostgreSQL.

```yaml
  redis:
    image: redis:7-alpine
    container_name: calls-redis
    restart: unless-stopped
    command: redis-server --maxmemory 512mb --maxmemory-policy allkeys-lru
    ports:
      - "6379:6379"
```

Dans le `users-service`, mettre en cache le XML de chaque utilisateur :

```javascript
const redis = require('redis');
const client = redis.createClient({ url: 'redis://redis:6379' });

async function getUserXml(extension) {
  const cacheKey = `user:xml:${extension}`;
  const cached = await client.get(cacheKey);
  if (cached) return cached;

  const user = await db.query('SELECT * FROM users WHERE extension = $1', [extension]);
  if (!user.rows.length) return null;

  const xml = buildUserXml(user.rows[0]);
  await client.setEx(cacheKey, 300, xml); // TTL 5 min
  return xml;
}

// Invalider le cache lors d'une mise à jour
async function updateUser(extension, data) {
  await db.query('UPDATE users SET ... WHERE extension = $1', [extension]);
  await client.del(`user:xml:${extension}`); // Invalidation immédiate
}
```

> Résultat : 99 % des lookups FreeSWITCH sont servis depuis Redis (~0,1 ms) au lieu de PostgreSQL (~5–10 ms).

---

### 2.2 Étendre la plage RTP

**Problème actuel :** 100 ports RTP = 50 appels simultanés maximum.
**Besoin à 10 000 users :** Au moins **2 000 appels simultanés** = 4 000 ports minimum.

Dans `freeswitch/conf/vars.xml` :
```xml
<!-- Avant : 100 ports = 50 appels -->
<X-PRE-PROCESS cmd="set" data="rtp_start_port=16384"/>
<X-PRE-PROCESS cmd="set" data="rtp_end_port=16484"/>

<!-- Après : 20 000 ports = 10 000 appels simultanés -->
<X-PRE-PROCESS cmd="set" data="rtp_start_port=16384"/>
<X-PRE-PROCESS cmd="set" data="rtp_end_port=36384"/>
```

Dans `docker-compose.yml` :
```yaml
ports:
  - "16384-36384:16384-36384/udp"
```

> **Attention Docker Desktop :** exposer 20 000 ports UDP dégrade les performances de Docker Desktop.
> Pour la production à grande échelle, utiliser Docker Engine sur Linux ou Kubernetes (voir Phase 3).

---

### 2.3 PgBouncer — Pool de connexions PostgreSQL

À 10 000+ utilisateurs avec `mod_xml_curl` et le `users-service`, PostgreSQL peut recevoir
des centaines de connexions simultanées. PostgreSQL supporte ~100–200 connexions max par instance.

```yaml
  pgbouncer:
    image: edoburu/pgbouncer:latest
    container_name: calls-pgbouncer
    restart: unless-stopped
    environment:
      DB_HOST: postgres
      DB_NAME: calls
      DB_USER: calls
      DB_PASSWORD: calls_secret
      POOL_MODE: transaction
      MAX_CLIENT_CONN: 1000
      DEFAULT_POOL_SIZE: 20
    ports:
      - "5432:5432"
    depends_on:
      - postgres
```

Connecter `users-service` sur `pgbouncer:5432` au lieu de `postgres:5432`.

---

### 2.4 Pool de media servers FreeSWITCH

**Limite d'un seul FreeSWITCH :** ~150 appels simultanés (CPU-bound sur l'encodage audio).

Pour 1 000–2 000 appels simultanés, il faut **10 à 15 instances** FreeSWITCH.

```yaml
  freeswitch-1:
    build: ./freeswitch
    container_name: freeswitch-1
    restart: unless-stopped
    environment:
      FS_INSTANCE_ID: "1"
    ports:
      - "5062:5062/tcp"
      - "5062:5062/udp"
      - "5066:5066/tcp"
      - "16384-20384:16384-20384/udp"  # 4000 ports = 2000 appels par instance

  freeswitch-2:
    build: ./freeswitch
    container_name: freeswitch-2
    restart: unless-stopped
    environment:
      FS_INSTANCE_ID: "2"
    ports:
      - "5072:5062/tcp"
      - "5072:5062/udp"
      - "5076:5066/tcp"
      - "20385-24384:16384-20384/udp"
  # ... répéter pour freeswitch-3 à freeswitch-N
```

> En Kubernetes (Phase 3), ce scaling est automatique via HPA.

---

### 2.5 Kamailio — Proxy SIP et load balancer WebSocket

**Problème :** Les 10 000 clients JsSIP se connectent directement à un FreeSWITCH → point unique de défaillance.

**Solution :** Introduire **Kamailio** comme proxy SIP frontal qui :
- Authentifie les `REGISTER` via la base PostgreSQL (sans toucher FreeSWITCH)
- Répartit les `INVITE` (appels) entre les instances FreeSWITCH disponibles
- Maintient le registrar distribué dans Redis

```yaml
  kamailio:
    image: kamailio/kamailio:5.8-alpine
    container_name: calls-kamailio
    restart: unless-stopped
    ports:
      - "5080:5080/tcp"
      - "5080:5080/udp"
      - "5088:5088/tcp"   # WebSocket SIP (remplace le port 5066 de FreeSWITCH)
    volumes:
      - ./kamailio/kamailio.cfg:/etc/kamailio/kamailio.cfg
    depends_on:
      - postgres
      - redis
```

Les clients JsSIP se connecteront à `ws://host:5088` (Kamailio) au lieu de `ws://host:5066` (FreeSWITCH directement).

---

### 2.6 NGINX — Load balancer WebSocket

Pour les connexions WebSocket SIP persistantes des clients JsSIP, le load balancing
doit être **sticky par client** (même connexion = même backend).

```nginx
upstream sip_ws_backends {
  # Sticky par clé WebSocket (même client = même Kamailio)
  hash $http_sec_websocket_key consistent;
  server kamailio-1:5088;
  server kamailio-2:5088;
  keepalive 300;
}

server {
  listen 5066;
  location / {
    proxy_pass http://sip_ws_backends;
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "Upgrade";
    proxy_read_timeout 3600s;   # WebSocket longue durée
  }
}
```

---

### Calendrier Phase 2

```
Semaine 2  → Étape 2.1 : Redis (cache mod_xml_curl)
             Étape 2.2 : Plage RTP étendue
             Étape 2.3 : PgBouncer
Semaine 3  → Étape 2.4 : 2ème instance FreeSWITCH (test de pool)
             Étape 2.5 : Kamailio (proxy SIP)
Semaine 4  → Étape 2.6 : NGINX WebSocket LB
             Tests de charge : 500 appels simultanés
```

---

## Phase 3 — Production cloud-native 10 000+ (semaines 5–8)

---

### 3.1 Kubernetes avec auto-scaling FreeSWITCH

Configurer un `HorizontalPodAutoscaler` sur la métrique `active_calls` exposée par FreeSWITCH :

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: freeswitch-hpa
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: freeswitch
  minReplicas: 3
  maxReplicas: 20
  metrics:
    - type: Pods
      pods:
        metric:
          name: freeswitch_active_calls
        target:
          type: AverageValue
          averageValue: "120"   # Scale up si > 120 appels/pod
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 30
      policies:
        - type: Pods
          value: 2
          periodSeconds: 15    # +2 pods toutes les 15 s si surcharge
    scaleDown:
      stabilizationWindowSeconds: 300  # Attendre 5 min avant de réduire
```

---

### 3.2 RTPEngine — Media proxy haute capacité

**Problème :** Chaque instance FreeSWITCH gère elle-même le RTP → limite ~150 appels/instance.

**Solution :** **RTPEngine** prend en charge tout le trafic media, 1 instance = 50 000+ sessions.

```yaml
  rtpengine:
    image: drachtio/rtpengine:latest
    container_name: calls-rtpengine
    restart: unless-stopped
    network_mode: host     # RTPEngine doit être en mode host pour le RTP
    command: >
      rtpengine
      --listen-ng=0.0.0.0:2223
      --port-min=30000
      --port-max=50000
      --log-level=4
```

Kamailio délègue la gestion RTP à RTPEngine via le module `rtpengine` :
```
modparam("rtpengine", "rtpengine_sock", "udp:rtpengine:2223")
```

---

### 3.3 Enregistrements centralisés (S3 / MinIO)

À 10 000 utilisateurs, stocker les WAV sur le volume Docker local est impossible.

```yaml
  minio:
    image: minio/minio:latest
    container_name: calls-minio
    restart: unless-stopped
    command: server /data --console-address ":9001"
    environment:
      MINIO_ROOT_USER: calls_admin
      MINIO_ROOT_PASSWORD: calls_secret_minio
    volumes:
      - minio_data:/data
    ports:
      - "9000:9000"
      - "9001:9001"
```

Configurer FreeSWITCH pour uploader après chaque appel (`record_post_process_exec`) :
```xml
<action application="set"
  data="record_post_process_exec=system:aws s3 cp ${rec_file} s3://calls-recordings/${rec_file}"/>
```

---

### 3.4 Monitoring — Prometheus + Grafana

**Métriques clés à surveiller :**

| Métrique | Seuil d'alerte | Action |
|---|---|---|
| `freeswitch_active_calls` > 800/instance | Warning | Vérifier HPA |
| `freeswitch_cpu` > 85 % pendant 1 min | Critical | Scale up immédiat |
| `redis_connected_clients` > 5 000 | Warning | Ajouter un nœud Redis |
| `pg_connections` > 150 | Warning | Vérifier PgBouncer |
| `extension_pool_free` < 1 000 | Critical | Étendre la plage d'extensions |
| `registration_drops` > 10/s | Critical | Vérifier Kamailio |

```yaml
  prometheus:
    image: prom/prometheus:latest
    volumes:
      - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml

  grafana:
    image: grafana/grafana:latest
    ports:
      - "3001:3000"
    volumes:
      - grafana_data:/var/lib/grafana
```

---

## 3. Dimensionnement pour 10 000+ utilisateurs

### Capacité par composant

| Composant | 1 instance supporte | Instances nécessaires (10 000 users, 1 000 appels) |
|---|---|---|
| FreeSWITCH | ~150 appels simultanés | **10 instances** (+ 2 de réserve = 12) |
| RTPEngine | ~50 000 sessions | **1 instance** (2 pour HA) |
| Kamailio | ~50 000 REGISTER/s | **2 instances** (HA active-active) |
| Redis | ~100 000 req/s | **1 instance** (Sentinel pour HA) |
| PostgreSQL | ~500 req/s | **1 primary + 1 replica** |
| PgBouncer | ~1 000 connexions clients | **1 instance par nœud app** |
| NGINX | ~50 000 connexions WS | **2 instances** (HA) |

### Ressources matérielles estimées

| Composant | Instances | CPU | RAM | Total CPU | Total RAM |
|---|---|---|---|---|---|
| FreeSWITCH | 12 | 4 vCPU | 4 GB | 48 vCPU | 48 GB |
| RTPEngine | 2 | 2 vCPU | 2 GB | 4 vCPU | 4 GB |
| Kamailio | 2 | 2 vCPU | 2 GB | 4 vCPU | 4 GB |
| Redis | 1 | 2 vCPU | 4 GB | 2 vCPU | 4 GB |
| PostgreSQL | 2 | 4 vCPU | 16 GB | 8 vCPU | 32 GB |
| PgBouncer | 2 | 1 vCPU | 512 MB | 2 vCPU | 1 GB |
| users-service | 3 | 2 vCPU | 1 GB | 6 vCPU | 3 GB |
| NGINX | 2 | 2 vCPU | 1 GB | 4 vCPU | 2 GB |
| MinIO | 1 | 2 vCPU | 4 GB | 2 vCPU | 4 GB |
| Prometheus/Grafana | 1 | 2 vCPU | 4 GB | 2 vCPU | 4 GB |
| **TOTAL** | **28** | | | **~82 vCPU** | **~106 GB** |

### Formule de dimensionnement FreeSWITCH

```
N_instances = ceil( (users × taux_activité × facteur_sécurité) / appels_par_instance )
            = ceil( (10 000 × 0.10 × 1.3) / 150 )
            = ceil( 1 300 / 150 )
            = ceil( 8.67 )
            = 9 instances  +  2 de réserve  =  11 instances
```

---

## 4. Architecture cible complète

```
Clients Web (JsSIP / WebRTC)
        │
        ▼
  NGINX (Load Balancer — sticky WebSocket)
     ┌──┴──┐
     │     │
  Kamailio-1  Kamailio-2     ← Proxy SIP cluster (auth via Redis/PG)
     └──┬──┘
        │  Dispatch appels (least-connections)
   ┌────┴──────────────┐
   │         │         │
  FS-01    FS-02  ...  FS-12  ← Pool FreeSWITCH (auto-scaling)
   │
RTPEngine                     ← Media proxy (50 000+ sessions)
        │
        ├─► Redis              ← Cache registrations, sessions, présence
        ├─► PgBouncer
        │       └─► PostgreSQL ← Utilisateurs, CDR, historique
        ├─► MinIO / S3         ← Enregistrements audio
        └─► Prometheus         ← Métriques
                └─► Grafana   ← Dashboards + Alerting
```

---

## 5. Ordre global d'exécution

```
Semaine 1   → Phase 1 : Supprimer le hardcode, users dynamiques (prérequis absolu)
Semaine 2   → Phase 2.1–2.3 : Redis + RTP étendu + PgBouncer
Semaine 3   → Phase 2.4–2.5 : Pool FreeSWITCH + Kamailio
Semaine 4   → Phase 2.6 : NGINX WebSocket LB + tests 500 appels simultanés
Semaines 5–6 → Phase 3.1–3.2 : Kubernetes HPA + RTPEngine
Semaine 7   → Phase 3.3–3.4 : MinIO + Prometheus/Grafana
Semaine 8   → Tests de charge k6 / SIPp : 1 000 appels simultanés, 10 000 registrations
```

---

## 6. Points d'attention critiques

### Extension pool épuisement
La plage `1000–99999` couvre 99 000 extensions. Si le produit dépasse ce seuil :
```sql
-- Étendre à 999 999 (900 000 extensions supplémentaires)
INSERT INTO extension_pool (extension)
SELECT lpad(generate_series(100000, 999999)::text, 0, '0')
WHERE NOT EXISTS (SELECT 1 FROM extension_pool WHERE extension = lpad(generate_series::text, 0, '0'));
```
Configurer l'alerte Prometheus sur `extension_pool_free < 1000`.

### Sécurité du endpoint `/api/users/session`
C'est le point le plus sensible de l'architecture : il retourne un mot de passe SIP fonctionnel.

| Niveau | Contexte | Protection |
|---|---|---|
| **1 – Dev** | Réseau interne uniquement | Accès limité à `localhost` / IP LAN |
| **2 – Production** | Accès public | Code de confirmation envoyé par email/SMS à l'inscription, demandé à la connexion |
| **3 – Production renforcée** | Multi-tenant / données sensibles | Authentification JWT complète (OAuth2 / SSO) |

Exemple niveau 2 — code de confirmation :
```javascript
// À l'inscription : générer et stocker un code à 6 chiffres
const confirmCode = Math.random().toString(36).slice(2, 8).toUpperCase();
await db.query('UPDATE users SET confirm_code = $1 WHERE id = $2', [confirmCode, userId]);
// Envoyer par email : "Votre code d'accès : AB3X9K"

// À la connexion : vérifier le code avant de retourner les credentials SIP
app.post('/api/users/session', async (req, res) => {
  const { user_id, confirm_code } = req.body;
  const row = await db.query(
    'SELECT extension, sip_password_enc, confirm_code FROM users WHERE id = $1',
    [user_id]
  );
  if (!row.rows.length || row.rows[0].confirm_code !== confirm_code)
    return res.status(401).json({ error: 'Code incorrect' });
  // ...retourner les credentials
});
```

### Sécurité en production
- Remplacer les mots de passe en clair (`calls_secret`) par des secrets Kubernetes ou HashiCorp Vault
- Activer TLS sur le WebSocket SIP (`wss://` au lieu de `ws://`) — obligatoire si l'app est accessible sur Internet
- Rate limiting sur `POST /api/users/session` (max 5 tentatives/min par IP)
- Mettre en place le rate limiting sur les REGISTER SIP (Kamailio : max 10 REGISTER/s par IP)
- Journaliser tous les CDR (Call Detail Records) dans PostgreSQL pour conformité légale

### HA1 et changement de mot de passe
Quand un utilisateur change son mot de passe, le hash HA1 doit être **recalculé ET le cache Redis invalidé** :
```javascript
async function changePassword(extension, newPassword, domain) {
  const newHa1 = computeHA1(extension, domain, newPassword);
  await db.query('UPDATE users SET ha1_hash = $1 WHERE extension = $2', [newHa1, extension]);
  await redis.del(`user:xml:${extension}`);  // Invalider le cache FS
  // L'utilisateur doit se ré-enregistrer côté JsSIP
}
```

### Tests de charge recommandés
Avant chaque mise en production, valider avec **SIPp** :
```bash
# Simuler 1 000 REGISTER simultanés
sipp -sn uas -p 5080 -mi kamailio-host -r 100 -rp 1000 -l 1000

# Simuler 500 appels simultanés
sipp -sn uac kamailio-host:5080 -r 50 -rp 1000 -l 500 -d 30000
```
