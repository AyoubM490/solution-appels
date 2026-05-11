-- Schéma principal : utilisateurs
CREATE TABLE users (
  id                BIGSERIAL    PRIMARY KEY,
  extension         VARCHAR(10)  NOT NULL UNIQUE,
  ha1_hash          CHAR(32)     NOT NULL,      -- MD5(extension:domain:sip_password)
  sip_password_enc  TEXT         NOT NULL,      -- AES-256-GCM chiffré (hex)
  display_name      VARCHAR(100) NOT NULL,
  enabled           BOOLEAN      DEFAULT true,
  created_at        TIMESTAMP    DEFAULT NOW(),
  last_seen_at      TIMESTAMP
);

-- Lookup rapide par extension (utilisé par mod_xml_curl à chaque REGISTER)
CREATE INDEX idx_users_extension    ON users(extension);
-- Recherche par nom (autocomplete frontend)
CREATE INDEX idx_users_display_name ON users(lower(display_name));

-- Pool des extensions libres (allocation atomique via FOR UPDATE SKIP LOCKED)
CREATE TABLE extension_pool (
  extension    VARCHAR(10) PRIMARY KEY,
  allocated    BOOLEAN     DEFAULT false,
  allocated_at TIMESTAMP
);

-- Pré-remplir la plage 1000–99999 (99 000 extensions pour 10 000+ utilisateurs)
INSERT INTO extension_pool (extension)
SELECT generate_series(1000, 99999)::text;

-- ── Phase 2 : tables Kamailio ────────────────────────────────────────────────

-- Table version (exigee par les modules Kamailio pour valider le schema)
CREATE TABLE version (
  table_name    VARCHAR(32) NOT NULL,
  table_version SMALLINT    NOT NULL DEFAULT 0,
  CONSTRAINT version_table_name_idx UNIQUE (table_name)
);
INSERT INTO version (table_name, table_version) VALUES ('dispatcher', 4);
INSERT INTO version (table_name, table_version) VALUES ('location',   9);
INSERT INTO version (table_name, table_version) VALUES ('location_attrs', 1);
INSERT INTO version (table_name, table_version) VALUES ('users',      7);

-- Table Kamailio dispatcher ───────────────────────────────────────────────────
-- Groupe 1 = instances FreeSWITCH (load balancing round-robin pondéré)
CREATE TABLE dispatcher (
  id          SERIAL       PRIMARY KEY,
  setid       INTEGER      NOT NULL DEFAULT 1,
  destination VARCHAR(255) NOT NULL,
  flags       INTEGER      NOT NULL DEFAULT 0,
  priority    INTEGER      NOT NULL DEFAULT 10,
  attrs       VARCHAR(128) DEFAULT '',
  description VARCHAR(255) DEFAULT ''
);

-- freeswitch-1 : SIP sur TCP port 5062
INSERT INTO dispatcher (setid, destination, flags, priority, description)
VALUES (1, 'sip:freeswitch-1:5062;transport=tcp', 0, 10, 'FreeSWITCH instance 1');

-- freeswitch-2 : SIP sur TCP port 5062 (même port interne, docker réseau différent)
INSERT INTO dispatcher (setid, destination, flags, priority, description)
VALUES (1, 'sip:freeswitch-2:5062;transport=tcp', 0, 10, 'FreeSWITCH instance 2');
