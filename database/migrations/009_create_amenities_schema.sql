BEGIN;

CREATE TABLE amenities (
    id BIGSERIAL PRIMARY KEY,
    source VARCHAR(100) NOT NULL,
    source_id VARCHAR(255) NOT NULL,
    category VARCHAR(30) NOT NULL CHECK (
        category IN ('transport', 'education', 'health', 'food', 'services', 'leisure')
    ),
    subcategory VARCHAR(50) NOT NULL,
    name VARCHAR(255),
    address VARCHAR(500),
    postcode VARCHAR(10),
    city VARCHAR(255),
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    geometry GEOMETRY(Point, 2154) NOT NULL,
    opening_hours JSONB,
    website VARCHAR(500),
    phone VARCHAR(50),
    metadata JSONB NOT NULL DEFAULT '{}'::jsonb,
    reference_date DATE NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (source, source_id)
);

CREATE INDEX amenities_geometry_gist_idx ON amenities USING GIST (geometry);
CREATE INDEX amenities_category_idx ON amenities (category, subcategory);
CREATE INDEX amenities_source_idx ON amenities (source);
CREATE INDEX amenities_reference_date_idx ON amenities (reference_date DESC);

CREATE TABLE location_amenity_distances (
    id BIGSERIAL PRIMARY KEY,
    location_id BIGINT NOT NULL REFERENCES locations(id) ON DELETE CASCADE,
    amenity_id BIGINT NOT NULL REFERENCES amenities(id) ON DELETE CASCADE,
    distance_m DOUBLE PRECISION NOT NULL CHECK (distance_m >= 0),
    calculated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    UNIQUE (location_id, amenity_id)
);

CREATE INDEX location_amenity_distances_location_idx
    ON location_amenity_distances (location_id, distance_m);

CREATE TABLE amenity_import_runs (
    id BIGSERIAL PRIMARY KEY,
    source VARCHAR(100) NOT NULL,
    dataset VARCHAR(255) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    finished_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    rows_read INTEGER NOT NULL DEFAULT 0 CHECK (rows_read >= 0),
    rows_valid INTEGER NOT NULL DEFAULT 0 CHECK (rows_valid >= 0),
    rows_rejected INTEGER NOT NULL DEFAULT 0 CHECK (rows_rejected >= 0),
    invalid_geometries INTEGER NOT NULL DEFAULT 0 CHECK (invalid_geometries >= 0),
    amenities_loaded INTEGER NOT NULL DEFAULT 0 CHECK (amenities_loaded >= 0),
    duplicates INTEGER NOT NULL DEFAULT 0 CHECK (duplicates >= 0),
    report JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE INDEX amenity_import_runs_source_started_idx
    ON amenity_import_runs (source, started_at DESC);

COMMIT;
