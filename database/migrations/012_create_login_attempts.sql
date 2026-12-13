BEGIN;

-- The email is stored only as a SHA-256 digest to avoid keeping extra personal data.
CREATE TABLE login_attempts (
    id BIGSERIAL PRIMARY KEY,
    email_hash CHAR(64) NOT NULL,
    attempted_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX login_attempts_email_time_idx ON login_attempts (email_hash, attempted_at DESC);

COMMIT;
