BEGIN;

INSERT INTO regions (code, name, geometry)
VALUES (
    'TEST-R',
    'TEST Region',
    ST_Multi(ST_GeomFromText('POLYGON((700000 6600000, 701000 6600000, 701000 6601000, 700000 6601000, 700000 6600000))', 2154))
)
ON CONFLICT (code) DO UPDATE
SET name = EXCLUDED.name,
    geometry = EXCLUDED.geometry,
    updated_at = NOW();

INSERT INTO departments (region_id, code, name, geometry)
VALUES (
    (SELECT id FROM regions WHERE code = 'TEST-R'),
    'TEST-D',
    'TEST Department',
    ST_Multi(ST_GeomFromText('POLYGON((700100 6600100, 700900 6600100, 700900 6600900, 700100 6600900, 700100 6600100))', 2154))
)
ON CONFLICT (code) DO UPDATE
SET region_id = EXCLUDED.region_id,
    name = EXCLUDED.name,
    geometry = EXCLUDED.geometry,
    updated_at = NOW();

INSERT INTO communes (department_id, insee_code, name, population, geometry)
VALUES (
    (SELECT id FROM departments WHERE code = 'TEST-D'),
    'TEST-C',
    'TEST Commune',
    1000,
    ST_Multi(ST_GeomFromText('POLYGON((700200 6600200, 700800 6600200, 700800 6600800, 700200 6600800, 700200 6600200))', 2154))
)
ON CONFLICT (insee_code) DO UPDATE
SET department_id = EXCLUDED.department_id,
    name = EXCLUDED.name,
    population = EXCLUDED.population,
    geometry = EXCLUDED.geometry,
    updated_at = NOW();

INSERT INTO iris (commune_id, code_iris, name, geometry)
VALUES (
    (SELECT id FROM communes WHERE insee_code = 'TEST-C'),
    'TEST-IRIS',
    'TEST IRIS',
    ST_Multi(ST_GeomFromText('POLYGON((700300 6600300, 700700 6600300, 700700 6600700, 700300 6600700, 700300 6600300))', 2154))
)
ON CONFLICT (code_iris) DO UPDATE
SET commune_id = EXCLUDED.commune_id,
    name = EXCLUDED.name,
    geometry = EXCLUDED.geometry,
    updated_at = NOW();

DELETE FROM locations WHERE source = 'TEST' AND source_id = 'TEST-LOCATION-1';

INSERT INTO locations (
    address,
    house_number,
    street_name,
    postcode,
    city,
    latitude,
    longitude,
    geometry,
    commune_id,
    iris_id,
    source,
    source_id
)
VALUES (
    '1 rue de test',
    '1',
    'rue de test',
    '00000',
    'TEST Commune',
    46.5,
    2.5,
    ST_SetSRID(ST_MakePoint(700500, 6600500), 2154),
    (SELECT id FROM communes WHERE insee_code = 'TEST-C'),
    (SELECT id FROM iris WHERE code_iris = 'TEST-IRIS'),
    'TEST',
    'TEST-LOCATION-1'
);

COMMIT;