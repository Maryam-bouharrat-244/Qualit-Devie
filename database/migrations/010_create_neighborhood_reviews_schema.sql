BEGIN;

CREATE TABLE neighborhood_reviews (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    iris_id BIGINT NOT NULL REFERENCES iris(id) ON DELETE RESTRICT,
    overall_rating SMALLINT NOT NULL CHECK (overall_rating BETWEEN 1 AND 5),
    title VARCHAR(120) NOT NULL CHECK (char_length(btrim(title)) BETWEEN 3 AND 120),
    body TEXT NOT NULL CHECK (char_length(btrim(body)) BETWEEN 20 AND 4000),
    residence_status VARCHAR(30) NOT NULL CHECK (
        residence_status IN ('resident', 'former_resident', 'worker', 'visitor', 'other')
    ),
    status VARCHAR(30) NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'published', 'rejected', 'hidden')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    published_at TIMESTAMPTZ
);

CREATE TABLE review_category_ratings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    review_id UUID NOT NULL REFERENCES neighborhood_reviews(id) ON DELETE CASCADE,
    category_code VARCHAR(50) NOT NULL CHECK (category_code IN (
        'atmosphere', 'noise', 'cleanliness', 'perceived_safety', 'transport',
        'shops', 'green_spaces', 'neighbourhood', 'traffic', 'parking',
        'family_life', 'accessibility', 'positive_points', 'negative_points'
    )),
    rating SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
    UNIQUE (review_id, category_code)
);

CREATE TABLE review_reports (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    review_id UUID NOT NULL REFERENCES neighborhood_reviews(id) ON DELETE CASCADE,
    reason VARCHAR(50) NOT NULL CHECK (reason IN (
        'spam', 'harassment', 'personal_data', 'illegal_content', 'other'
    )),
    details TEXT CHECK (details IS NULL OR char_length(details) <= 1000),
    status VARCHAR(30) NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'reviewed', 'dismissed')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE review_moderation_events (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    review_id UUID NOT NULL REFERENCES neighborhood_reviews(id) ON DELETE CASCADE,
    action VARCHAR(50) NOT NULL CHECK (action IN ('publish', 'reject', 'hide', 'restore')),
    reason TEXT CHECK (reason IS NULL OR char_length(reason) <= 1000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX neighborhood_reviews_iris_published_idx
    ON neighborhood_reviews (iris_id, published_at DESC, id DESC)
    WHERE status = 'published';
CREATE INDEX review_category_ratings_category_review_idx
    ON review_category_ratings (category_code, review_id);
CREATE INDEX review_reports_pending_idx ON review_reports (status, created_at) WHERE status = 'pending';
CREATE INDEX review_moderation_events_review_idx
    ON review_moderation_events (review_id, created_at DESC);

COMMIT;