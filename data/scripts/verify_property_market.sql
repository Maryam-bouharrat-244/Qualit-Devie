SELECT 'property_transactions' AS entity, COUNT(*) AS row_count
FROM property_transactions
UNION ALL
SELECT 'property_market_statistics', COUNT(*)
FROM property_market_statistics
UNION ALL
SELECT 'property_market_import_runs', COUNT(*)
FROM property_market_import_runs;

SELECT COUNT(*) AS duplicate_mutations
FROM (
    SELECT mutation_id
    FROM property_transactions
    GROUP BY mutation_id
    HAVING COUNT(*) > 1
) AS duplicates;

SELECT
    COUNT(*) FILTER (WHERE iris_id IS NULL) AS unmatched_iris,
    COUNT(*) FILTER (WHERE commune_id IS NULL) AS unmatched_commune,
    COUNT(*) FILTER (WHERE ST_SRID(geometry) <> 2154) AS wrong_srid,
    COUNT(*) FILTER (WHERE ST_IsEmpty(geometry)) AS empty_geometry
FROM property_transactions;

SELECT COUNT(*) AS statistics_below_publication_threshold
FROM property_market_statistics
WHERE transaction_count < 5;

SELECT
    COUNT(*) AS logical_duplicates
FROM (
    SELECT iris_id, commune_id, period_type, period_start, property_type
    FROM property_market_statistics
    GROUP BY iris_id, commune_id, period_type, period_start, property_type
    HAVING COUNT(*) > 1
) AS duplicates;

EXPLAIN (ANALYZE, BUFFERS)
SELECT
    reference_year,
    period_type,
    period_start,
    property_type,
    transaction_count,
    median_price_per_sqm,
    average_price_per_sqm
FROM property_market_statistics
WHERE iris_id = (SELECT id FROM iris WHERE code_iris = '751041404')
ORDER BY period_start DESC, period_type, property_type;