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

-- Pré-remplir la plage 1000–9999 (9 000 extensions pour la Phase 1)
INSERT INTO extension_pool (extension)
SELECT generate_series(1000, 9999)::text;
