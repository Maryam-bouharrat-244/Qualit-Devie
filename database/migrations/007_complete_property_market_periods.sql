BEGIN;

ALTER TABLE property_transactions
    DROP CONSTRAINT property_transactions_property_type_check,
    DROP CONSTRAINT property_transactions_built_surface_check,
    DROP CONSTRAINT property_transactions_price_per_sqm_check,
    ALTER COLUMN built_surface DROP NOT NULL,
    ALTER COLUMN price_per_sqm DROP NOT NULL,
    ADD CONSTRAINT property_transactions_property_type_check CHECK (
        property_type IN ('apartment', 'house', 'land', 'other')
    ),
    ADD CONSTRAINT property_transactions_built_surface_check CHECK (
        built_surface IS NULL OR built_surface > 0
    ),
    ADD CONSTRAINT property_transactions_price_per_sqm_check CHECK (
        price_per_sqm IS NULL OR price_per_sqm > 0
    );

ALTER TABLE property_market_statistics
    DROP CONSTRAINT property_market_statistics_property_type_check,
    DROP CONSTRAINT property_market_statistics_median_price_per_sqm_check,
    DROP CONSTRAINT property_market_statistics_average_price_per_sqm_check,
    DROP CONSTRAINT property_market_statistics_lower_quartile_price_per_sqm_check,
    DROP CONSTRAINT property_market_statistics_check,
    DROP CONSTRAINT property_market_statistics_average_built_surface_check,
    ALTER COLUMN median_price_per_sqm DROP NOT NULL,
    ALTER COLUMN average_price_per_sqm DROP NOT NULL,
    ALTER COLUMN lower_quartile_price_per_sqm DROP NOT NULL,
    ALTER COLUMN upper_quartile_price_per_sqm DROP NOT NULL,
    ALTER COLUMN average_built_surface DROP NOT NULL,
    ADD COLUMN period_type VARCHAR(10) NOT NULL DEFAULT 'year',
    ADD COLUMN period_start DATE,
    ADD COLUMN period_end DATE,
    ADD CONSTRAINT property_market_statistics_property_type_check CHECK (
        property_type IN ('all', 'apartment', 'house', 'land', 'other')
    ),
    ADD CONSTRAINT property_market_statistics_median_price_per_sqm_check CHECK (
        median_price_per_sqm IS NULL OR median_price_per_sqm > 0
    ),
    ADD CONSTRAINT property_market_statistics_average_price_per_sqm_check CHECK (
        average_price_per_sqm IS NULL OR average_price_per_sqm > 0
    ),
    ADD CONSTRAINT property_market_statistics_lower_quartile_price_per_sqm_check CHECK (
        lower_quartile_price_per_sqm IS NULL OR lower_quartile_price_per_sqm > 0
    ),
    ADD CONSTRAINT property_market_statistics_upper_quartile_price_per_sqm_check CHECK (
        upper_quartile_price_per_sqm IS NULL
        OR lower_quartile_price_per_sqm IS NULL
        OR upper_quartile_price_per_sqm >= lower_quartile_price_per_sqm
    ),
    ADD CONSTRAINT property_market_statistics_average_built_surface_check CHECK (
        average_built_surface IS NULL OR average_built_surface > 0
    );

UPDATE property_market_statistics
SET
    period_start = MAKE_DATE(reference_year, 1, 1),
    period_end = MAKE_DATE(reference_year, 12, 31);

ALTER TABLE property_market_statistics
    ALTER COLUMN period_start SET NOT NULL,
    ALTER COLUMN period_end SET NOT NULL,
    ADD CONSTRAINT property_market_statistics_period_check CHECK (
        period_type IN ('year', 'quarter')
        AND period_start <= period_end
        AND EXTRACT(YEAR FROM period_start)::INTEGER = reference_year
    );

DROP INDEX property_market_statistics_iris_unique_idx;
DROP INDEX property_market_statistics_commune_unique_idx;

CREATE UNIQUE INDEX property_market_statistics_iris_unique_idx
    ON property_market_statistics (iris_id, period_type, period_start, property_type)
    WHERE iris_id IS NOT NULL;
CREATE UNIQUE INDEX property_market_statistics_commune_unique_idx
    ON property_market_statistics (commune_id, period_type, period_start, property_type)
    WHERE commune_id IS NOT NULL;

ALTER TABLE property_market_statistics
    ALTER COLUMN period_type DROP DEFAULT;

COMMIT;