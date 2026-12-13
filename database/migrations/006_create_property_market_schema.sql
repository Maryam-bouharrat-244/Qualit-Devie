BEGIN;

CREATE TABLE property_market_import_runs (
    id BIGSERIAL PRIMARY KEY,
    dataset VARCHAR(100) NOT NULL,
    source_url TEXT NOT NULL,
    source_sha1 VARCHAR(40),
    reference_year INTEGER NOT NULL CHECK (reference_year BETWEEN 1900 AND 2200),
    geography_year INTEGER NOT NULL CHECK (geography_year BETWEEN 1900 AND 2200),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    rows_read INTEGER NOT NULL DEFAULT 0 CHECK (rows_read >= 0),
    rows_valid INTEGER NOT NULL DEFAULT 0 CHECK (rows_valid >= 0),
    rows_skipped INTEGER NOT NULL DEFAULT 0 CHECK (rows_skipped >= 0),
    duplicate_rows INTEGER NOT NULL DEFAULT 0 CHECK (duplicate_rows >= 0),
    unmatched_rows INTEGER NOT NULL DEFAULT 0 CHECK (unmatched_rows >= 0),
    transactions_imported INTEGER NOT NULL DEFAULT 0 CHECK (transactions_imported >= 0),
    aggregates_computed INTEGER NOT NULL DEFAULT 0 CHECK (aggregates_computed >= 0),
    error_count INTEGER NOT NULL DEFAULT 0 CHECK (error_count >= 0),
    report JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX property_market_import_runs_dataset_year_idx
    ON property_market_import_runs (dataset, reference_year, started_at DESC);

CREATE TABLE property_transactions (
    id BIGSERIAL PRIMARY KEY,
    mutation_id VARCHAR(255) NOT NULL UNIQUE,
    import_run_id BIGINT NOT NULL REFERENCES property_market_import_runs(id),
    mutation_date DATE NOT NULL,
    department_code VARCHAR(10) NOT NULL,
    commune_codes VARCHAR(10)[] NOT NULL,
    commune_id BIGINT REFERENCES communes(id),
    iris_id BIGINT REFERENCES iris(id),
    property_type VARCHAR(20) NOT NULL CHECK (property_type IN ('apartment', 'house')),
    property_type_code VARCHAR(20) NOT NULL,
    sale_value NUMERIC(15, 2) NOT NULL CHECK (sale_value > 0),
    built_surface NUMERIC(12, 2) NOT NULL CHECK (built_surface > 0),
    land_surface NUMERIC(12, 2) NOT NULL CHECK (land_surface >= 0),
    principal_rooms INTEGER NOT NULL CHECK (principal_rooms >= 0),
    price_per_sqm NUMERIC(15, 2) NOT NULL CHECK (price_per_sqm > 0),
    geometry GEOMETRY(Point, 2154) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT property_transactions_commune_codes_check CHECK (
        CARDINALITY(commune_codes) > 0
    )
);

CREATE INDEX property_transactions_import_run_id_idx ON property_transactions (import_run_id);
CREATE INDEX property_transactions_geometry_gist_idx
    ON property_transactions USING GIST (geometry);
CREATE INDEX property_transactions_iris_lookup_idx
    ON property_transactions (iris_id, mutation_date, property_type)
    WHERE iris_id IS NOT NULL;
CREATE INDEX property_transactions_commune_lookup_idx
    ON property_transactions (commune_id, mutation_date, property_type)
    WHERE commune_id IS NOT NULL;

CREATE TABLE property_market_statistics (
    id BIGSERIAL PRIMARY KEY,
    iris_id BIGINT REFERENCES iris(id) ON DELETE CASCADE,
    commune_id BIGINT REFERENCES communes(id) ON DELETE CASCADE,
    reference_year INTEGER NOT NULL CHECK (reference_year BETWEEN 1900 AND 2200),
    property_type VARCHAR(20) NOT NULL CHECK (
        property_type IN ('all', 'apartment', 'house')
    ),
    transaction_count INTEGER NOT NULL CHECK (transaction_count >= 5),
    median_sale_value NUMERIC(15, 2) NOT NULL CHECK (median_sale_value > 0),
    median_price_per_sqm NUMERIC(15, 2) NOT NULL CHECK (median_price_per_sqm > 0),
    average_price_per_sqm NUMERIC(15, 2) NOT NULL CHECK (average_price_per_sqm > 0),
    lower_quartile_price_per_sqm NUMERIC(15, 2) NOT NULL CHECK (
        lower_quartile_price_per_sqm > 0
    ),
    upper_quartile_price_per_sqm NUMERIC(15, 2) NOT NULL CHECK (
        upper_quartile_price_per_sqm >= lower_quartile_price_per_sqm
    ),
    average_built_surface NUMERIC(12, 2) NOT NULL CHECK (average_built_surface > 0),
    source_id VARCHAR(100) NOT NULL DEFAULT 'DVF_PLUS',
    calculation_version VARCHAR(50) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT property_market_statistics_single_geography_check CHECK (
        (iris_id IS NOT NULL)::INTEGER + (commune_id IS NOT NULL)::INTEGER = 1
    ),
    CONSTRAINT property_market_statistics_quartiles_check CHECK (
        median_price_per_sqm >= lower_quartile_price_per_sqm
        AND median_price_per_sqm <= upper_quartile_price_per_sqm
    )
);

CREATE UNIQUE INDEX property_market_statistics_iris_unique_idx
    ON property_market_statistics (iris_id, reference_year, property_type)
    WHERE iris_id IS NOT NULL;
CREATE UNIQUE INDEX property_market_statistics_commune_unique_idx
    ON property_market_statistics (commune_id, reference_year, property_type)
    WHERE commune_id IS NOT NULL;
CREATE INDEX property_market_statistics_iris_lookup_idx
    ON property_market_statistics (iris_id, reference_year DESC, property_type)
    WHERE iris_id IS NOT NULL;
CREATE INDEX property_market_statistics_commune_lookup_idx
    ON property_market_statistics (commune_id, reference_year DESC, property_type)
    WHERE commune_id IS NOT NULL;

COMMIT;