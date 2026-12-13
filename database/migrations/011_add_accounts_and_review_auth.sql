BEGIN;

CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(254) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(30) NOT NULL DEFAULT 'member' CHECK (role IN ('member', 'moderator')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    disabled_at TIMESTAMPTZ,
    UNIQUE (email)
);

CREATE TABLE user_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash CHAR(64) NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMPTZ
);

CREATE INDEX user_sessions_active_token_idx ON user_sessions (token_hash, expires_at)
    WHERE revoked_at IS NULL;

ALTER TABLE neighborhood_reviews ADD COLUMN user_id UUID REFERENCES users(id) ON DELETE RESTRICT;
ALTER TABLE review_reports ADD COLUMN reporter_user_id UUID REFERENCES users(id) ON DELETE RESTRICT;
ALTER TABLE review_moderation_events ADD COLUMN moderator_user_id UUID REFERENCES users(id) ON DELETE RESTRICT;

ALTER TABLE neighborhood_reviews ALTER COLUMN user_id SET NOT NULL;
ALTER TABLE review_reports ALTER COLUMN reporter_user_id SET NOT NULL;
ALTER TABLE review_moderation_events ALTER COLUMN moderator_user_id SET NOT NULL;

CREATE INDEX neighborhood_reviews_author_created_idx ON neighborhood_reviews (user_id, created_at DESC);
CREATE UNIQUE INDEX review_reports_reporter_review_unique ON review_reports (review_id, reporter_user_id);

COMMIT;