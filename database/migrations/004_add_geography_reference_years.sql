BEGIN;

ALTER TABLE regions ADD COLUMN reference_year INTEGER;
ALTER TABLE departments ADD COLUMN reference_year INTEGER;
ALTER TABLE communes ADD COLUMN reference_year INTEGER;
ALTER TABLE iris ADD COLUMN reference_year INTEGER;

ALTER TABLE regions
    ADD CONSTRAINT regions_reference_year_check CHECK (reference_year BETWEEN 1900 AND 2200);
ALTER TABLE departments
    ADD CONSTRAINT departments_reference_year_check CHECK (reference_year BETWEEN 1900 AND 2200);
ALTER TABLE communes
    ADD CONSTRAINT communes_reference_year_check CHECK (reference_year BETWEEN 1900 AND 2200);
ALTER TABLE iris
    ADD CONSTRAINT iris_reference_year_check CHECK (reference_year BETWEEN 1900 AND 2200);

CREATE INDEX regions_reference_year_idx ON regions (reference_year);
CREATE INDEX departments_reference_year_idx ON departments (reference_year);
CREATE INDEX communes_reference_year_idx ON communes (reference_year);
CREATE INDEX iris_reference_year_idx ON iris (reference_year);

CREATE TABLE geography_import_runs (
    id BIGSERIAL PRIMARY KEY,
    dataset VARCHAR(100) NOT NULL,
    source_url TEXT NOT NULL,
    reference_year INTEGER NOT NULL CHECK (reference_year BETWEEN 1900 AND 2200),
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    imported_count INTEGER,
    invalid_geometry_count INTEGER,
    repaired_geometry_count INTEGER,
    empty_geometry_count INTEGER,
    report JSONB
);

CREATE INDEX geography_import_runs_dataset_year_idx
    ON geography_import_runs (dataset, reference_year, started_at DESC);

COMMIT;