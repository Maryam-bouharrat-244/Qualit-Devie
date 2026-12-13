BEGIN;

CREATE TABLE environmental_sources (
    id BIGSERIAL PRIMARY KEY,
    source_code VARCHAR(100) NOT NULL UNIQUE,
    provider VARCHAR(255) NOT NULL,
    dataset_name VARCHAR(255) NOT NULL,
    source_url TEXT NOT NULL,
    license VARCHAR(255) NOT NULL,
    reference_year INTEGER NOT NULL CHECK (reference_year BETWEEN 1900 AND 2200),
    downloaded_at TIMESTAMPTZ,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE environmental_observations (
    id BIGSERIAL PRIMARY KEY,
    source_id BIGINT NOT NULL REFERENCES environmental_sources(id) ON DELETE CASCADE,
    source_record_id VARCHAR(255) NOT NULL,
    category VARCHAR(30) NOT NULL CHECK (
        category IN ('air_quality', 'noise', 'natural_risk', 'technological_risk')
    ),
    phenomenon VARCHAR(100) NOT NULL,
    indicator VARCHAR(100),
    value_numeric DOUBLE PRECISION,
    value_text TEXT,
    unit VARCHAR(50),
    status VARCHAR(30) NOT NULL CHECK (
        status IN (
            'available', 'not_available', 'insufficient_data',
            'confidential', 'not_applicable', 'error'
        )
    ),
    data_quality VARCHAR(10) CHECK (data_quality IN ('high', 'medium', 'low')),
    observation_date DATE,
    period_start DATE,
    period_end DATE,
    method VARCHAR(100),
    original_classification TEXT,
    geometry GEOMETRY(Geometry, 2154) NOT NULL,
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT environmental_observations_value_check CHECK (
        value_numeric IS NOT NULL OR value_text IS NOT NULL OR status <> 'available'
    ),
    CONSTRAINT environmental_observations_period_check CHECK (
        period_start IS NULL OR period_end IS NULL OR period_start <= period_end
    ),
    UNIQUE (source_id, source_record_id)
);

CREATE INDEX environmental_observations_geometry_gist_idx
    ON environmental_observations USING GIST (geometry);
CREATE INDEX environmental_observations_category_idx
    ON environmental_observations (category, phenomenon);
CREATE INDEX environmental_observations_dates_idx
    ON environmental_observations (observation_date DESC, period_start DESC);

CREATE TABLE environmental_import_runs (
    id BIGSERIAL PRIMARY KEY,
    source_id BIGINT NOT NULL REFERENCES environmental_sources(id),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    rows_read INTEGER NOT NULL DEFAULT 0 CHECK (rows_read >= 0),
    rows_valid INTEGER NOT NULL DEFAULT 0 CHECK (rows_valid >= 0),
    rows_rejected INTEGER NOT NULL DEFAULT 0 CHECK (rows_rejected >= 0),
    invalid_geometries INTEGER NOT NULL DEFAULT 0 CHECK (invalid_geometries >= 0),
    transformed_geometries INTEGER NOT NULL DEFAULT 0 CHECK (transformed_geometries >= 0),
    observations_loaded INTEGER NOT NULL DEFAULT 0 CHECK (observations_loaded >= 0),
    unmatched_observations INTEGER NOT NULL DEFAULT 0 CHECK (unmatched_observations >= 0),
    report JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX environmental_import_runs_source_started_idx
    ON environmental_import_runs (source_id, started_at DESC);

COMMIT;