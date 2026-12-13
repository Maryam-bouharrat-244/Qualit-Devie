BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis') THEN
        RAISE EXCEPTION 'PostGIS must be enabled before creating the geographic schema';
    END IF;
END
$$;

CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE TABLE regions (
    id BIGSERIAL PRIMARY KEY,
    code VARCHAR(10) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    geometry GEOMETRY(MultiPolygon, 2154),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX regions_geometry_gist_idx ON regions USING GIST (geometry);

CREATE TABLE departments (
    id BIGSERIAL PRIMARY KEY,
    region_id BIGINT NOT NULL REFERENCES regions(id),
    code VARCHAR(10) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    geometry GEOMETRY(MultiPolygon, 2154),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX departments_region_id_idx ON departments (region_id);
CREATE INDEX departments_geometry_gist_idx ON departments USING GIST (geometry);

CREATE TABLE communes (
    id BIGSERIAL PRIMARY KEY,
    department_id BIGINT NOT NULL REFERENCES departments(id),
    insee_code VARCHAR(10) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    population INTEGER,
    geometry GEOMETRY(MultiPolygon, 2154),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX communes_department_id_idx ON communes (department_id);
CREATE INDEX communes_geometry_gist_idx ON communes USING GIST (geometry);
CREATE INDEX communes_name_gin_idx ON communes USING GIN (name gin_trgm_ops);

CREATE TABLE iris (
    id BIGSERIAL PRIMARY KEY,
    commune_id BIGINT NOT NULL REFERENCES communes(id),
    code_iris VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(255),
    geometry GEOMETRY(MultiPolygon, 2154),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX iris_commune_id_idx ON iris (commune_id);
CREATE INDEX iris_geometry_gist_idx ON iris USING GIST (geometry);

CREATE TABLE locations (
    id BIGSERIAL PRIMARY KEY,
    address VARCHAR(500) NOT NULL,
    house_number VARCHAR(20),
    street_name VARCHAR(255),
    postcode VARCHAR(10),
    city VARCHAR(255),
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    geometry GEOMETRY(Point, 2154) NOT NULL,
    commune_id BIGINT REFERENCES communes(id),
    iris_id BIGINT REFERENCES iris(id),
    source VARCHAR(100),
    source_id VARCHAR(255),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX locations_geometry_gist_idx ON locations USING GIST (geometry);
CREATE INDEX locations_postcode_idx ON locations (postcode);
CREATE INDEX locations_commune_id_idx ON locations (commune_id);
CREATE INDEX locations_iris_id_idx ON locations (iris_id);
CREATE INDEX locations_address_gin_idx ON locations USING GIN (address gin_trgm_ops);

COMMIT;