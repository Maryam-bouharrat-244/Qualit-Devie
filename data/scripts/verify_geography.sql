SELECT 'regions' AS entity, reference_year, COUNT(*) AS entity_count
FROM regions
GROUP BY reference_year
UNION ALL
SELECT 'departments', reference_year, COUNT(*)
FROM departments
GROUP BY reference_year
UNION ALL
SELECT 'communes', reference_year, COUNT(*)
FROM communes
GROUP BY reference_year
UNION ALL
SELECT 'iris', reference_year, COUNT(*)
FROM iris
GROUP BY reference_year
ORDER BY entity, reference_year;

SELECT
    'regions' AS entity,
    COUNT(*) FILTER (WHERE geometry IS NULL) AS null_count,
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND ST_IsEmpty(geometry)) AS empty_count,
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry)) AS invalid_count,
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND ST_SRID(geometry) <> 2154) AS wrong_srid_count
FROM regions
UNION ALL
SELECT
    'departments',
    COUNT(*) FILTER (WHERE geometry IS NULL),
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND ST_IsEmpty(geometry)),
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry)),
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND ST_SRID(geometry) <> 2154)
FROM departments
UNION ALL
SELECT
    'communes',
    COUNT(*) FILTER (WHERE geometry IS NULL),
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND ST_IsEmpty(geometry)),
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry)),
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND ST_SRID(geometry) <> 2154)
FROM communes
UNION ALL
SELECT
    'iris',
    COUNT(*) FILTER (WHERE geometry IS NULL),
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND ST_IsEmpty(geometry)),
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND NOT ST_IsValid(geometry)),
    COUNT(*) FILTER (WHERE geometry IS NOT NULL AND ST_SRID(geometry) <> 2154)
FROM iris
ORDER BY entity;

SELECT
    (SELECT COUNT(*) FROM departments AS child LEFT JOIN regions AS parent ON parent.id = child.region_id WHERE parent.id IS NULL) AS orphan_departments,
    (SELECT COUNT(*) FROM communes AS child LEFT JOIN departments AS parent ON parent.id = child.department_id WHERE parent.id IS NULL) AS orphan_communes,
    (SELECT COUNT(*) FROM iris AS child LEFT JOIN communes AS parent ON parent.id = child.commune_id WHERE parent.id IS NULL) AS orphan_iris;

SELECT dataset, reference_year, status, imported_count, invalid_geometry_count,
       repaired_geometry_count, empty_geometry_count, finished_at
FROM geography_import_runs
ORDER BY id DESC;