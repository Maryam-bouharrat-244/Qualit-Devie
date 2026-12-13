SELECT source_id, reference_year, category, COUNT(*) AS definition_count
FROM indicator_definitions
GROUP BY source_id, reference_year, category
ORDER BY source_id, category;

SELECT
    definition.source_id,
    definition.reference_year,
    COUNT(*) AS value_count,
    COUNT(*) FILTER (WHERE value.value_numeric IS NULL) AS null_value_count,
    COUNT(*) FILTER (WHERE value.metadata->>'availability' = 'confidential') AS confidential_count,
    COUNT(*) FILTER (WHERE NOT value.metadata ? 'source_variable') AS missing_source_variable_count,
    COUNT(*) FILTER (WHERE NOT value.metadata ? 'geography_year') AS missing_geography_year_count
FROM indicator_values AS value
JOIN indicator_definitions AS definition ON definition.id = value.indicator_definition_id
GROUP BY definition.source_id, definition.reference_year
ORDER BY definition.source_id;

SELECT COUNT(*) AS duplicate_iris_values
FROM (
    SELECT indicator_definition_id, iris_id, reference_year
    FROM indicator_values
    WHERE iris_id IS NOT NULL
    GROUP BY indicator_definition_id, iris_id, reference_year
    HAVING COUNT(*) > 1
) AS duplicates;

SELECT COUNT(*) AS orphan_indicator_values
FROM indicator_values AS value
LEFT JOIN indicator_definitions AS definition ON definition.id = value.indicator_definition_id
WHERE definition.id IS NULL;

SELECT dataset, source_id, reference_year, geography_year, status,
       rows_read, rows_matched, rows_unmatched, values_imported,
       null_values, duplicate_values, error_count, finished_at
FROM indicator_import_runs
ORDER BY id DESC;