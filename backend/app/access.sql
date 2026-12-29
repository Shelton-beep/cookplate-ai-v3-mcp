CREATE TABLE IF NOT EXISTS cp_users (
 id uuid PRIMARY KEY, handle text UNIQUE NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS cp_keys (
 credential bytea PRIMARY KEY, account uuid NOT NULL REFERENCES cp_users, public_key bytea NOT NULL,
 counter bigint NOT NULL, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS cp_spaces (
 id uuid PRIMARY KEY, name text NOT NULL, personal boolean NOT NULL
);
CREATE TABLE IF NOT EXISTS cp_members (
 space uuid NOT NULL REFERENCES cp_spaces, account uuid NOT NULL REFERENCES cp_users,
 role text NOT NULL CHECK(role IN ('owner','admin','caregiver','viewer')),
 PRIMARY KEY(space,account)
);
CREATE UNIQUE INDEX IF NOT EXISTS cp_one_owner ON cp_members(space) WHERE role='owner';
CREATE INDEX IF NOT EXISTS cp_member_accounts ON cp_members(account);
CREATE TABLE IF NOT EXISTS cp_sessions (
 token bytea PRIMARY KEY, account uuid NOT NULL REFERENCES cp_users,
 created_at timestamptz NOT NULL DEFAULT now(), touched timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS cp_challenges (
 token bytea PRIMARY KEY, challenge bytea NOT NULL, action text NOT NULL, account uuid,
 handle text, expires timestamptz NOT NULL DEFAULT now()+interval '3 minutes'
);
CREATE TABLE IF NOT EXISTS cp_invitations (
 id uuid PRIMARY KEY, space uuid NOT NULL REFERENCES cp_spaces,
 issuer uuid NOT NULL REFERENCES cp_users, recipient uuid NOT NULL REFERENCES cp_users,
 role text NOT NULL CHECK(role IN ('admin','caregiver','viewer')),
 expires timestamptz NOT NULL DEFAULT now()+interval '48 hours', UNIQUE(space,recipient)
);
CREATE TABLE IF NOT EXISTS cp_audit (
 actor uuid NOT NULL REFERENCES cp_users, space uuid REFERENCES cp_spaces,
 action text NOT NULL, subject uuid, created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS cp_limits (
 bucket text PRIMARY KEY, hits int NOT NULL, expires timestamptz NOT NULL
);
-- NULL is the quarantined, pre-authentication kitchen. No automatic first-user claim.
ALTER TABLE cp_inventory ADD COLUMN IF NOT EXISTS space uuid REFERENCES cp_spaces;
ALTER TABLE cp_plans ADD COLUMN IF NOT EXISTS space uuid REFERENCES cp_spaces;
CREATE INDEX IF NOT EXISTS cp_space_inventory ON cp_inventory(space, available);
CREATE INDEX IF NOT EXISTS cp_space_plans ON cp_plans(space,created_at DESC);
