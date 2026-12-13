from __future__ import annotations

import csv
import hashlib
import json
import os
import re
import subprocess
import urllib.request
import zipfile
from dataclasses import asdict
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Callable, Iterable, Mapping

REQUIRED_COLUMNS = {
    "idmutation",
    "datemut",
    "coddep",
    "l_codinsee",
    "libnatmut",
    "valeurfonc",
    "sbati",
    "sterr",
    "codtypbien",
    "libtypbien",
    "geompar_x",
    "geompar_y",
}

PROPERTY_TYPES = {
    "UN APPARTEMENT": "apartment",
    "UNE MAISON": "house",
    "UN TERRAIN": "land",
}
HTTP_HEADERS = {"User-Agent": "quality-life-dvf-import/0.1"}
CSV_ENTRY_PATTERN = re.compile(r"(?:^|/)dvf_plus_d[^/]+\.csv$", re.IGNORECASE)


@dataclass(frozen=True)
class Transaction:
    mutation_id: str
    mutation_date: date
    department_code: str
    commune_codes: tuple[str, ...]
    property_type: str
    property_type_code: str
    sale_value: Decimal
    built_surface: Decimal | None
    land_surface: Decimal
    principal_rooms: int
    price_per_sqm: Decimal | None
    x_lambert93: Decimal
    y_lambert93: Decimal


@dataclass(frozen=True)
class Dataset:
    name: str
    source_url: str
    archive_name: str
    reference_year: int
    geography_year: int
    expected_size: int | None = None
    expected_sha1: str | None = None


@dataclass
class ImportReport:
    dataset: str
    source_url: str
    source_sha1: str | None
    reference_year: int
    geography_year: int
    rows_read: int
    rows_valid: int
    rows_skipped: int
    duplicate_rows: int
    unmatched_rows: int
    transactions_imported: int
    aggregates_computed: int
    error_count: int
    status: str
    started_at: str
    finished_at: str
    error: str | None = None


def parse_decimal(raw_value: str | None) -> Decimal:
    try:
        return Decimal((raw_value or "0").strip().replace(",", "."))
    except InvalidOperation as error:
        raise ValueError(f"Invalid DVF+ numeric value: {raw_value!r}") from error


def parse_commune_codes(raw_value: str) -> tuple[str, ...]:
    return tuple(code.strip() for code in raw_value.split(",") if code.strip())


def principal_rooms(row: Mapping[str, str], property_type: str) -> int:
    if property_type not in {"apartment", "house"}:
        return 0
    prefix = "nbapt" if property_type == "apartment" else "nbmai"
    return sum(room_count * int(parse_decimal(row.get(f"{prefix}{room_count}pp"))) for room_count in range(1, 6))


def normalize_row(row: Mapping[str, str]) -> Transaction | None:
    missing = REQUIRED_COLUMNS - row.keys()
    if missing:
        raise ValueError(f"Missing DVF+ columns: {sorted(missing)}")

    property_type = PROPERTY_TYPES.get(row["libtypbien"].strip().upper(), "other")
    sale_value = parse_decimal(row["valeurfonc"])
    raw_built_surface = parse_decimal(row["sbati"])
    built_surface = raw_built_surface if raw_built_surface > 0 else None
    raw_price_per_sqm = (
        (sale_value / built_surface).quantize(Decimal("0.01"))
        if built_surface is not None
        else None
    )
    price_per_sqm = raw_price_per_sqm if raw_price_per_sqm and raw_price_per_sqm > 0 else None
    commune_codes = parse_commune_codes(row["l_codinsee"])
    x_lambert93 = parse_decimal(row["geompar_x"])
    y_lambert93 = parse_decimal(row["geompar_y"])
    if row["libnatmut"].strip() != "Vente":
        return None
    if (
        not row["idmutation"].strip()
        or not commune_codes
        or sale_value <= 0
        or x_lambert93 <= 0
        or y_lambert93 <= 0
    ):
        return None

    return Transaction(
        mutation_id=row["idmutation"].strip(),
        mutation_date=date.fromisoformat(row["datemut"].strip()),
        department_code=row["coddep"].strip(),
        commune_codes=commune_codes,
        property_type=property_type,
        property_type_code=row["codtypbien"].strip(),
        sale_value=sale_value,
        built_surface=built_surface,
        land_surface=parse_decimal(row["sterr"]),
        principal_rooms=principal_rooms(row, property_type),
        price_per_sqm=price_per_sqm,
        x_lambert93=x_lambert93,
        y_lambert93=y_lambert93,
    )


def normalize_rows(rows: Iterable[Mapping[str, str]]) -> tuple[list[Transaction], int]:
    transactions: dict[str, Transaction] = {}
    duplicates = 0
    for row in rows:
        transaction = normalize_row(row)
        if transaction is None:
            continue
        existing = transactions.get(transaction.mutation_id)
        if existing is not None:
            if existing != transaction:
                raise ValueError(f"Conflicting DVF+ rows for mutation {transaction.mutation_id}")
            duplicates += 1
            continue
        transactions[transaction.mutation_id] = transaction
    return list(transactions.values()), duplicates


def database_command(*arguments: str) -> list[str]:
    return [
        "psql",
        "--host",
        os.getenv("POSTGRES_HOST", "db"),
        "--port",
        os.getenv("POSTGRES_PORT", "5432"),
        "--username",
        os.environ["POSTGRES_USER"],
        "--dbname",
        os.environ["POSTGRES_DB"],
        "--no-psqlrc",
        *arguments,
    ]


def database_environment() -> dict[str, str]:
    environment = os.environ.copy()
    environment["PGPASSWORD"] = os.environ["POSTGRES_PASSWORD"]
    return environment


def query(statement: str) -> str:
    result = subprocess.run(
        database_command(
            "--set",
            "ON_ERROR_STOP=1",
            "--tuples-only",
            "--no-align",
            "--quiet",
            "--command",
            statement,
        ),
        check=True,
        text=True,
        capture_output=True,
        env=database_environment(),
    )
    return result.stdout.strip()


def sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def file_sha1(source: Path) -> str:
    digest = hashlib.sha1(usedforsecurity=False)
    with source.open("rb") as input_file:
        for chunk in iter(lambda: input_file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_archive(source: Path, dataset: Dataset) -> str:
    if dataset.expected_size is not None and source.stat().st_size != dataset.expected_size:
        raise RuntimeError(
            f"Unexpected size for {source.name}: {source.stat().st_size}, "
            f"expected {dataset.expected_size}"
        )
    checksum = file_sha1(source)
    if dataset.expected_sha1 and checksum.casefold() != dataset.expected_sha1.casefold():
        raise RuntimeError(f"SHA-1 mismatch for {source.name}")
    with zipfile.ZipFile(source) as archive:
        corrupt_entry = archive.testzip()
        if corrupt_entry:
            raise RuntimeError(f"Corrupt DVF+ archive entry: {corrupt_entry}")
        if not any(CSV_ENTRY_PATTERN.search(entry.filename) for entry in archive.infolist()):
            raise RuntimeError(f"No DVF+ departmental CSV found in {source.name}")
    return checksum


def download_archive(dataset: Dataset) -> Path:
    configured_source = os.getenv("DVF_SOURCE_FILE")
    if configured_source:
        source = Path(configured_source).resolve()
        if not source.is_file():
            raise FileNotFoundError(source)
        return source

    raw_directory = Path(os.getenv("DVF_RAW_DIR", "/data/raw/dvf"))
    raw_directory.mkdir(parents=True, exist_ok=True)
    destination = raw_directory / dataset.archive_name
    if destination.exists():
        return destination

    download_url = os.getenv("DVF_DOWNLOAD_URL")
    if not download_url:
        raise RuntimeError(
            "DVF_DOWNLOAD_URL is required because the official Box page issues "
            "short-lived download URLs"
        )
    temporary = destination.with_suffix(destination.suffix + ".part")
    request = urllib.request.Request(download_url, headers=HTTP_HEADERS)
    with urllib.request.urlopen(request, timeout=180) as response, temporary.open("wb") as output:
        while chunk := response.read(1024 * 1024):
            output.write(chunk)
    temporary.replace(destination)
    return destination


def write_staging(source: Path, destination: Path) -> tuple[int, int, int, int, int]:
    csv.field_size_limit(10 * 1024 * 1024)
    rows_read = 0
    rows_valid = 0
    rows_skipped = 0
    duplicate_rows = 0
    error_count = 0
    mutation_ids: set[str] = set()
    fieldnames = [
        "mutation_id",
        "mutation_date",
        "department_code",
        "commune_codes",
        "property_type",
        "property_type_code",
        "sale_value",
        "built_surface",
        "land_surface",
        "principal_rooms",
        "price_per_sqm",
        "x_lambert93",
        "y_lambert93",
    ]

    with zipfile.ZipFile(source) as archive, destination.open(
        "w", encoding="utf-8", newline=""
    ) as output_file:
        writer = csv.writer(output_file, delimiter=";")
        writer.writerow(fieldnames)
        entries = sorted(
            (entry for entry in archive.infolist() if CSV_ENTRY_PATTERN.search(entry.filename)),
            key=lambda entry: entry.filename,
        )
        for entry in entries:
            with archive.open(entry) as raw_file:
                input_file = (line.decode("utf-8-sig") for line in raw_file)
                reader = csv.DictReader(input_file, delimiter="|")
                missing = REQUIRED_COLUMNS - set(reader.fieldnames or [])
                if missing:
                    raise RuntimeError(
                        f"Missing DVF+ columns in {entry.filename}: {sorted(missing)}"
                    )
                for row in reader:
                    rows_read += 1
                    try:
                        transaction = normalize_row(row)
                    except (AttributeError, TypeError, ValueError):
                        error_count += 1
                        continue
                    if transaction is None:
                        rows_skipped += 1
                        continue
                    if transaction.mutation_id in mutation_ids:
                        duplicate_rows += 1
                        continue
                    mutation_ids.add(transaction.mutation_id)
                    writer.writerow(
                        [
                            transaction.mutation_id,
                            transaction.mutation_date.isoformat(),
                            transaction.department_code,
                            ",".join(transaction.commune_codes),
                            transaction.property_type,
                            transaction.property_type_code,
                            transaction.sale_value,
                            transaction.built_surface,
                            transaction.land_surface,
                            transaction.principal_rooms,
                            transaction.price_per_sqm,
                            transaction.x_lambert93,
                            transaction.y_lambert93,
                        ]
                    )
                    rows_valid += 1
    return rows_read, rows_valid, rows_skipped, duplicate_rows, error_count


def start_import_run(dataset: Dataset, started_at: str) -> int:
    output = query(
        f"""
        INSERT INTO property_market_import_runs (
            dataset, source_url, source_sha1, reference_year, geography_year,
            started_at, status
        ) VALUES (
            {sql_literal(dataset.name)}, {sql_literal(dataset.source_url)},
            {sql_literal(dataset.expected_sha1) if dataset.expected_sha1 else 'NULL'},
            {dataset.reference_year}, {dataset.geography_year},
            {sql_literal(started_at)}::timestamptz, 'running'
        ) RETURNING id
        """
    )
    return int(output)


def bulk_upsert(staging_file: Path, import_run_id: int) -> tuple[int, int]:
    script = f"""
    BEGIN;
    CREATE TEMP TABLE staging_property_transactions (
        mutation_id TEXT NOT NULL,
        mutation_date DATE NOT NULL,
        department_code TEXT NOT NULL,
        commune_codes TEXT NOT NULL,
        property_type TEXT NOT NULL,
        property_type_code TEXT NOT NULL,
        sale_value NUMERIC NOT NULL,
        built_surface NUMERIC,
        land_surface NUMERIC NOT NULL,
        principal_rooms INTEGER NOT NULL,
        price_per_sqm NUMERIC,
        x_lambert93 NUMERIC NOT NULL,
        y_lambert93 NUMERIC NOT NULL
    ) ON COMMIT DROP;
    \\copy staging_property_transactions FROM {sql_literal(str(staging_file))} WITH (FORMAT csv, HEADER true, DELIMITER ';');

        DELETE FROM property_transactions AS transaction
        WHERE transaction.department_code IN (
                SELECT DISTINCT department_code FROM staging_property_transactions
        )
            AND NOT EXISTS (
                SELECT 1
                FROM staging_property_transactions AS staging
                WHERE staging.mutation_id = transaction.mutation_id
        );

    WITH staged AS (
        SELECT
            source.*,
            ST_SetSRID(ST_MakePoint(source.x_lambert93, source.y_lambert93), 2154) AS geometry
        FROM staging_property_transactions AS source
    )
    INSERT INTO property_transactions (
        mutation_id, import_run_id, mutation_date, department_code, commune_codes,
        commune_id, iris_id, property_type, property_type_code, sale_value,
        built_surface, land_surface, principal_rooms, price_per_sqm, geometry
    )
    SELECT
        staged.mutation_id,
        {import_run_id},
        staged.mutation_date,
        staged.department_code,
        string_to_array(staged.commune_codes, ','),
        COALESCE(matched_iris.commune_id, matched_commune.id),
        matched_iris.id,
        staged.property_type,
        staged.property_type_code,
        staged.sale_value,
        staged.built_surface,
        staged.land_surface,
        staged.principal_rooms,
        staged.price_per_sqm,
        staged.geometry
    FROM staged
    LEFT JOIN LATERAL (
        SELECT iris.id, iris.commune_id
        FROM iris
        WHERE ST_Covers(iris.geometry, staged.geometry)
        ORDER BY iris.id
        LIMIT 1
    ) AS matched_iris ON TRUE
    LEFT JOIN LATERAL (
        SELECT commune.id
        FROM communes AS commune
        WHERE commune.insee_code = ANY(string_to_array(staged.commune_codes, ','))
           OR ST_Covers(commune.geometry, staged.geometry)
        ORDER BY
            (commune.insee_code = ANY(string_to_array(staged.commune_codes, ','))) DESC,
            commune.id
        LIMIT 1
    ) AS matched_commune ON TRUE
    ON CONFLICT (mutation_id) DO UPDATE SET
        import_run_id = EXCLUDED.import_run_id,
        mutation_date = EXCLUDED.mutation_date,
        department_code = EXCLUDED.department_code,
        commune_codes = EXCLUDED.commune_codes,
        commune_id = EXCLUDED.commune_id,
        iris_id = EXCLUDED.iris_id,
        property_type = EXCLUDED.property_type,
        property_type_code = EXCLUDED.property_type_code,
        sale_value = EXCLUDED.sale_value,
        built_surface = EXCLUDED.built_surface,
        land_surface = EXCLUDED.land_surface,
        principal_rooms = EXCLUDED.principal_rooms,
        price_per_sqm = EXCLUDED.price_per_sqm,
        geometry = EXCLUDED.geometry,
        updated_at = NOW();
    ANALYZE property_transactions;
    COMMIT;
    """
    subprocess.run(
        database_command("--set", "ON_ERROR_STOP=1"),
        input=script,
        check=True,
        text=True,
        env=database_environment(),
    )
    output = query(
        f"""
        SELECT COUNT(*), COUNT(*) FILTER (WHERE iris_id IS NULL)
        FROM property_transactions
        WHERE import_run_id = {import_run_id}
        """
    )
    imported, unmatched = output.split("|")
    return int(imported), int(unmatched)


def aggregate_sql(geography: str, minimum_sample_size: int) -> str:
    if geography not in {"iris", "commune"}:
        raise ValueError(f"Unsupported aggregate geography: {geography}")
    geography_column = f"{geography}_id"
    other_column = "commune_id" if geography == "iris" else "iris_id"
    return f"""
    WITH source AS (
        SELECT
            {geography_column} AS geography_id,
            mutation_date,
            property_type,
            sale_value,
            price_per_sqm,
            built_surface
        FROM property_transactions
        WHERE {geography_column} IS NOT NULL
    ), expanded AS (
        SELECT
            source.geography_id,
            EXTRACT(YEAR FROM source.mutation_date)::INTEGER AS reference_year,
            period.period_type,
            period.period_start,
            period.period_end,
            category.property_type,
            source.sale_value,
            source.price_per_sqm,
            source.built_surface
        FROM source
        CROSS JOIN LATERAL (
            VALUES (source.property_type), ('all')
        ) AS category(property_type)
        CROSS JOIN LATERAL (
            VALUES
                (
                    'year',
                    DATE_TRUNC('year', source.mutation_date)::DATE,
                    (DATE_TRUNC('year', source.mutation_date) + INTERVAL '1 year - 1 day')::DATE
                ),
                (
                    'quarter',
                    DATE_TRUNC('quarter', source.mutation_date)::DATE,
                    (DATE_TRUNC('quarter', source.mutation_date) + INTERVAL '3 months - 1 day')::DATE
                )
        ) AS period(period_type, period_start, period_end)
    ), aggregated AS (
        SELECT
            geography_id,
            reference_year,
            period_type,
            period_start,
            period_end,
            property_type,
            COUNT(*)::INTEGER AS transaction_count,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY sale_value) AS median_sale_value,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY price_per_sqm) AS median_price_per_sqm,
            AVG(price_per_sqm) AS average_price_per_sqm,
            PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY price_per_sqm) AS lower_quartile_price_per_sqm,
            PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY price_per_sqm) AS upper_quartile_price_per_sqm,
            AVG(built_surface) AS average_built_surface
        FROM expanded
        GROUP BY geography_id, reference_year, period_type, period_start, period_end, property_type
        HAVING COUNT(*) >= {minimum_sample_size}
    )
    INSERT INTO property_market_statistics (
        {geography_column}, {other_column}, reference_year, period_type,
        period_start, period_end, property_type,
        transaction_count, median_sale_value, median_price_per_sqm,
        average_price_per_sqm, lower_quartile_price_per_sqm,
        upper_quartile_price_per_sqm, average_built_surface, calculation_version
    )
    SELECT
        geography_id, NULL, reference_year, period_type, period_start, period_end,
        property_type, transaction_count,
        median_sale_value, median_price_per_sqm, average_price_per_sqm,
        lower_quartile_price_per_sqm, upper_quartile_price_per_sqm,
        average_built_surface, 'dvf-plus-v2'
    FROM aggregated
    ON CONFLICT ({geography_column}, period_type, period_start, property_type)
        WHERE {geography_column} IS NOT NULL
    DO UPDATE SET
        transaction_count = EXCLUDED.transaction_count,
        median_sale_value = EXCLUDED.median_sale_value,
        median_price_per_sqm = EXCLUDED.median_price_per_sqm,
        average_price_per_sqm = EXCLUDED.average_price_per_sqm,
        lower_quartile_price_per_sqm = EXCLUDED.lower_quartile_price_per_sqm,
        upper_quartile_price_per_sqm = EXCLUDED.upper_quartile_price_per_sqm,
        average_built_surface = EXCLUDED.average_built_surface,
        calculation_version = EXCLUDED.calculation_version,
        updated_at = NOW();
    """


def compute_aggregates() -> int:
    minimum_sample_size = int(os.getenv("DVF_MIN_SAMPLE_SIZE", "5"))
    if minimum_sample_size < 5:
        raise ValueError("DVF_MIN_SAMPLE_SIZE must be at least 5")
    script = f"""
    BEGIN;
    DELETE FROM property_market_statistics;
    {aggregate_sql('iris', minimum_sample_size)}
    {aggregate_sql('commune', minimum_sample_size)}
    ANALYZE property_market_statistics;
    COMMIT;
    """
    subprocess.run(
        database_command("--set", "ON_ERROR_STOP=1"),
        input=script,
        check=True,
        text=True,
        env=database_environment(),
    )
    return int(query("SELECT COUNT(*) FROM property_market_statistics") or "0")


def finish_import_run(import_run_id: int, report: ImportReport) -> None:
    payload = json.dumps(asdict(report), ensure_ascii=False, separators=(",", ":"))
    query(
        f"""
        UPDATE property_market_import_runs SET
            source_sha1 = {sql_literal(report.source_sha1) if report.source_sha1 else 'NULL'},
            finished_at = {sql_literal(report.finished_at)}::timestamptz,
            status = {sql_literal(report.status)},
            rows_read = {report.rows_read},
            rows_valid = {report.rows_valid},
            rows_skipped = {report.rows_skipped},
            duplicate_rows = {report.duplicate_rows},
            unmatched_rows = {report.unmatched_rows},
            transactions_imported = {report.transactions_imported},
            aggregates_computed = {report.aggregates_computed},
            error_count = {report.error_count},
            report = {sql_literal(payload)}::jsonb
        WHERE id = {import_run_id}
        """
    )


def run_import(
    dataset: Dataset,
    stage: Callable[[Path], tuple[int, int, int, int, int]] | None = None,
) -> ImportReport:
    started_at = datetime.now(UTC).isoformat()
    import_run_id = start_import_run(dataset, started_at)
    reports_directory = Path(os.getenv("DVF_REPORTS_DIR", "/data/reports/dvf"))
    reports_directory.mkdir(parents=True, exist_ok=True)
    staging_file = reports_directory / f"{dataset.name}-{dataset.reference_year}-staging.csv"
    metrics = (0, 0, 0, 0, 0)
    checksum: str | None = None
    transactions_imported = 0
    unmatched_rows = 0
    aggregates_computed = 0
    try:
        if stage is None:
            source = download_archive(dataset)
            checksum = verify_archive(source, dataset)
            metrics = write_staging(source, staging_file)
        else:
            metrics = stage(staging_file)
        transactions_imported, unmatched_rows = bulk_upsert(staging_file, import_run_id)
        aggregates_computed = compute_aggregates()
        report = ImportReport(
            dataset=dataset.name,
            source_url=dataset.source_url,
            source_sha1=checksum,
            reference_year=dataset.reference_year,
            geography_year=dataset.geography_year,
            rows_read=metrics[0],
            rows_valid=metrics[1],
            rows_skipped=metrics[2],
            duplicate_rows=metrics[3],
            unmatched_rows=unmatched_rows,
            transactions_imported=transactions_imported,
            aggregates_computed=aggregates_computed,
            error_count=metrics[4],
            status="succeeded",
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
        )
    except Exception as error:
        report = ImportReport(
            dataset=dataset.name,
            source_url=dataset.source_url,
            source_sha1=checksum,
            reference_year=dataset.reference_year,
            geography_year=dataset.geography_year,
            rows_read=metrics[0],
            rows_valid=metrics[1],
            rows_skipped=metrics[2],
            duplicate_rows=metrics[3],
            unmatched_rows=unmatched_rows,
            transactions_imported=transactions_imported,
            aggregates_computed=aggregates_computed,
            error_count=metrics[4] + 1,
            status="failed",
            started_at=started_at,
            finished_at=datetime.now(UTC).isoformat(),
            error=str(error),
        )
        finish_import_run(import_run_id, report)
        destination = reports_directory / f"{dataset.name}-{dataset.reference_year}.json"
        destination.write_text(json.dumps(asdict(report), ensure_ascii=False, indent=2), encoding="utf-8")
        raise
    else:
        finish_import_run(import_run_id, report)
        destination = reports_directory / f"{dataset.name}-{dataset.reference_year}.json"
        destination.write_text(json.dumps(asdict(report), ensure_ascii=False, indent=2), encoding="utf-8")
        staging_file.unlink(missing_ok=True)
        print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
        return report