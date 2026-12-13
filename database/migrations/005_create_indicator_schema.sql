BEGIN;

CREATE TABLE indicator_definitions (
    id BIGSERIAL PRIMARY KEY,
    code VARCHAR(100) NOT NULL,
    category VARCHAR(50) NOT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT NOT NULL,
    unit VARCHAR(50) NOT NULL,
    source_id VARCHAR(100) NOT NULL,
    reference_year INTEGER NOT NULL CHECK (reference_year BETWEEN 1900 AND 2200),
    geography_level VARCHAR(30) NOT NULL CHECK (geography_level IN ('IRIS', 'COMMUNE', 'LOCATION')),
    calculation_version VARCHAR(50),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (code, source_id, reference_year, geography_level)
);

CREATE INDEX indicator_definitions_category_idx ON indicator_definitions (category);
CREATE INDEX indicator_definitions_source_year_idx
    ON indicator_definitions (source_id, reference_year);

CREATE TABLE indicator_values (
    id BIGSERIAL PRIMARY KEY,
    indicator_definition_id BIGINT NOT NULL REFERENCES indicator_definitions(id) ON DELETE CASCADE,
    iris_id BIGINT REFERENCES iris(id) ON DELETE CASCADE,
    commune_id BIGINT REFERENCES communes(id) ON DELETE CASCADE,
    location_id BIGINT REFERENCES locations(id) ON DELETE CASCADE,
    value_numeric DOUBLE PRECISION,
    value_text TEXT,
    unit VARCHAR(50) NOT NULL,
    reference_year INTEGER NOT NULL CHECK (reference_year BETWEEN 1900 AND 2200),
    source_id VARCHAR(100) NOT NULL,
    is_imputed BOOLEAN NOT NULL DEFAULT FALSE,
    calculation_version VARCHAR(50),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT indicator_values_single_geography_check CHECK (
        (iris_id IS NOT NULL)::INTEGER
        + (commune_id IS NOT NULL)::INTEGER
        + (location_id IS NOT NULL)::INTEGER = 1
    ),
    CONSTRAINT indicator_values_value_check CHECK (
        value_numeric IS NOT NULL
        OR value_text IS NOT NULL
        OR metadata ? 'availability'
    )
);

CREATE UNIQUE INDEX indicator_values_iris_unique_idx
    ON indicator_values (indicator_definition_id, iris_id, reference_year)
    WHERE iris_id IS NOT NULL;
CREATE UNIQUE INDEX indicator_values_commune_unique_idx
    ON indicator_values (indicator_definition_id, commune_id, reference_year)
    WHERE commune_id IS NOT NULL;
CREATE UNIQUE INDEX indicator_values_location_unique_idx
    ON indicator_values (indicator_definition_id, location_id, reference_year)
    WHERE location_id IS NOT NULL;
CREATE INDEX indicator_values_iris_lookup_idx
    ON indicator_values (iris_id, reference_year, indicator_definition_id)
    WHERE iris_id IS NOT NULL;
CREATE INDEX indicator_values_commune_lookup_idx
    ON indicator_values (commune_id, reference_year, indicator_definition_id)
    WHERE commune_id IS NOT NULL;
CREATE INDEX indicator_values_location_lookup_idx
    ON indicator_values (location_id, reference_year, indicator_definition_id)
    WHERE location_id IS NOT NULL;

CREATE TABLE indicator_import_runs (
    id BIGSERIAL PRIMARY KEY,
    dataset VARCHAR(100) NOT NULL,
    source_url TEXT NOT NULL,
    source_id VARCHAR(100) NOT NULL,
    reference_year INTEGER NOT NULL CHECK (reference_year BETWEEN 1900 AND 2200),
    geography_year INTEGER NOT NULL CHECK (geography_year BETWEEN 1900 AND 2200),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    rows_read INTEGER NOT NULL DEFAULT 0,
    rows_matched INTEGER NOT NULL DEFAULT 0,
    rows_unmatched INTEGER NOT NULL DEFAULT 0,
    values_imported INTEGER NOT NULL DEFAULT 0,
    null_values INTEGER NOT NULL DEFAULT 0,
    duplicate_values INTEGER NOT NULL DEFAULT 0,
    error_count INTEGER NOT NULL DEFAULT 0,
    report JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX indicator_import_runs_dataset_year_idx
    ON indicator_import_runs (dataset, reference_year, started_at DESC);

COMMIT;