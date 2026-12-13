from __future__ import annotations

import csv
import json
import os
import re
import subprocess
import urllib.request
import zipfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Callable, Mapping, Sequence

HTTP_HEADERS = {"User-Agent": "quality-life-insee-import/0.1"}
AVAILABILITY_MARKERS = {
    "s": "confidential",
    "nd": "not_available",
    "ns": "not_significant",
}


@dataclass(frozen=True)
class Indicator:
    code: str
    category: str
    name: str
    description: str
    unit: str
    source_variable: str | None
    calculation: Callable[[Mapping[str, float | None], float | None], float | None] | None = None
    calculation_version: str | None = None
    formula: str | None = None


@dataclass(frozen=True)
class Dataset:
    name: str
    source_id: str
    source_url: str
    reference_year: int
    geography_year: int
    raw_subdirectory: str
    archive_name: str
    csv_name: str
    indicators: tuple[Indicator, ...]


@dataclass
class ImportReport:
    dataset: str
    source_id: str
    source_url: str
    reference_year: int
    geography_year: int
    rows_read: int
    rows_matched: int
    rows_unmatched: int
    unmatched_iris_codes: list[str]
    values_imported: int
    null_values: int
    duplicate_values: int
    error_count: int
    status: str
    started_at: str
    finished_at: str
    error: str | None = None


def ratio(numerator: str, denominator: str, multiplier: float = 100.0):
    def calculate(values: Mapping[str, float | None], area_km2: float | None) -> float | None:
        top = values.get(numerator)
        bottom = values.get(denominator)
        if top is None or bottom in {None, 0}:
            return None
        return top / bottom * multiplier

    return calculate


def sum_ratio(numerators: Sequence[str], denominator: str, multiplier: float = 100.0):
    def calculate(values: Mapping[str, float | None], area_km2: float | None) -> float | None:
        parts = [values.get(variable) for variable in numerators]
        bottom = values.get(denominator)
        if any(value is None for value in parts) or bottom in {None, 0}:
            return None
        return sum(value for value in parts if value is not None) / bottom * multiplier

    return calculate


def density(population_variable: str):
    def calculate(values: Mapping[str, float | None], area_km2: float | None) -> float | None:
        population = values.get(population_variable)
        if population is None or area_km2 in {None, 0}:
            return None
        return population / area_km2

    return calculate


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
        database_command("--tuples-only", "--no-align", "--field-separator", "|", "--command", statement),
        check=True,
        text=True,
        capture_output=True,
        env=database_environment(),
    )
    return result.stdout.strip()


def sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def download_and_extract(dataset: Dataset) -> Path:
    root = Path(os.getenv("INSEE_RAW_DIR", "/data/raw/insee")) / dataset.raw_subdirectory
    root.mkdir(parents=True, exist_ok=True)
    archive = root / dataset.archive_name
    if not archive.exists():
        request = urllib.request.Request(dataset.source_url, headers=HTTP_HEADERS)
        temporary = archive.with_suffix(".part")
        with urllib.request.urlopen(request, timeout=180) as response, temporary.open("wb") as output:
            while chunk := response.read(1024 * 1024):
                output.write(chunk)
        temporary.replace(archive)
    extracted = root / "extracted"
    extracted.mkdir(exist_ok=True)
    destination = extracted / dataset.csv_name
    if not destination.exists():
        with zipfile.ZipFile(archive) as source:
            source.extractall(extracted)
    if not destination.exists():
        raise FileNotFoundError(f"Expected {dataset.csv_name} in {archive}")
    return destination


def known_iris_areas() -> dict[str, float]:
    output = query(
        """
        SELECT code_iris, ST_Area(geometry) / 1000000.0
        FROM iris
        WHERE geometry IS NOT NULL
        """
    )
    return {
        code: float(area)
        for line in output.splitlines()
        if line
        for code, area in [line.split("|", 1)]
    }


def parse_numeric(raw_value: str | None) -> tuple[float | None, dict[str, str]]:
    value = (raw_value or "").strip()
    if not value:
        return None, {"availability": "not_available"}
    marker = AVAILABILITY_MARKERS.get(value.casefold())
    if marker:
        return None, {"availability": marker, "source_marker": value}
    try:
        return float(value.replace(",", ".")), {}
    except ValueError as error:
        raise ValueError(f"Unexpected numeric value: {value}") from error


def required_variables(indicators: Sequence[Indicator]) -> set[str]:
    variables = {indicator.source_variable for indicator in indicators if indicator.source_variable}
    for indicator in indicators:
        if indicator.formula:
            variables.update(re.findall(r"[PC]\d{2}_[A-Z0-9_]+", indicator.formula))
    return variables


def definition_sql(dataset: Dataset) -> str:
    statements = []
    for indicator in dataset.indicators:
        statements.append(
            f"""
            INSERT INTO indicator_definitions (
                code, category, name, description, unit, source_id, reference_year,
                geography_level, calculation_version
            ) VALUES (
                {sql_literal(indicator.code)}, {sql_literal(indicator.category)},
                {sql_literal(indicator.name)}, {sql_literal(indicator.description)},
                {sql_literal(indicator.unit)}, {sql_literal(dataset.source_id)},
                {dataset.reference_year}, 'IRIS',
                {sql_literal(indicator.calculation_version) if indicator.calculation_version else 'NULL'}
            )
            ON CONFLICT (code, source_id, reference_year, geography_level) DO UPDATE SET
                category = EXCLUDED.category,
                name = EXCLUDED.name,
                description = EXCLUDED.description,
                unit = EXCLUDED.unit,
                calculation_version = EXCLUDED.calculation_version,
                updated_at = NOW();
            """
        )
    return "\n".join(statements)


def write_long_values(dataset: Dataset, source: Path, destination: Path) -> tuple[int, int, list[str], int, int]:
    areas = known_iris_areas()
    known_codes = set(areas)
    rows_read = 0
    rows_matched = 0
    unmatched: list[str] = []
    null_values = 0
    values_written = 0
    variables = required_variables(dataset.indicators)

    with source.open("r", encoding="utf-8-sig", newline="") as input_file, destination.open(
        "w", encoding="utf-8", newline=""
    ) as output_file:
        reader = csv.DictReader(input_file, delimiter=";")
        missing = ({"IRIS"} | variables) - set(reader.fieldnames or [])
        if missing:
            raise RuntimeError(f"Missing source columns: {sorted(missing)}")
        writer = csv.writer(output_file, delimiter=";")
        writer.writerow(["iris_code", "indicator_code", "value_numeric", "metadata"])

        for row in reader:
            rows_read += 1
            iris_code = row["IRIS"].strip()
            if iris_code not in known_codes:
                unmatched.append(iris_code)
                continue
            rows_matched += 1
            parsed: dict[str, float | None] = {}
            availability: dict[str, dict[str, str]] = {}
            for variable in variables:
                parsed[variable], availability[variable] = parse_numeric(row.get(variable))

            for indicator in dataset.indicators:
                metadata: dict[str, object] = {
                    "source_dataset": dataset.name,
                    "source_variable": indicator.source_variable,
                    "geography": "IRIS",
                    "geography_year": dataset.geography_year,
                    "reference_year": dataset.reference_year,
                }
                if indicator.source_variable:
                    value = parsed[indicator.source_variable]
                    metadata.update(availability[indicator.source_variable])
                else:
                    assert indicator.calculation is not None
                    value = indicator.calculation(parsed, areas[iris_code])
                    metadata.update(
                        {
                            "formula": indicator.formula,
                            "calculation_version": indicator.calculation_version,
                        }
                    )
                    if value is None:
                        metadata["availability"] = "not_available"
                if value is None:
                    null_values += 1
                writer.writerow(
                    [
                        iris_code,
                        indicator.code,
                        "" if value is None else format(value, ".15g"),
                        json.dumps(metadata, ensure_ascii=False, separators=(",", ":")),
                    ]
                )
                values_written += 1
    return rows_read, rows_matched, sorted(set(unmatched)), values_written, null_values


def bulk_upsert(dataset: Dataset, values_file: Path) -> None:
    script = f"""
    BEGIN;
    {definition_sql(dataset)}
    CREATE TEMP TABLE staging_indicator_values (
        iris_code TEXT NOT NULL,
        indicator_code TEXT NOT NULL,
        value_numeric DOUBLE PRECISION,
        metadata JSONB NOT NULL
    ) ON COMMIT DROP;
    \\copy staging_indicator_values FROM {sql_literal(str(values_file))} WITH (FORMAT csv, HEADER true, DELIMITER ';');
    INSERT INTO indicator_values (
        indicator_definition_id, iris_id, value_numeric, unit, reference_year,
        source_id, is_imputed, calculation_version, metadata
    )
    SELECT
        definition.id,
        iris.id,
        staging.value_numeric,
        definition.unit,
        definition.reference_year,
        definition.source_id,
        FALSE,
        definition.calculation_version,
        staging.metadata
    FROM staging_indicator_values AS staging
    JOIN iris ON iris.code_iris = staging.iris_code
    JOIN indicator_definitions AS definition
      ON definition.code = staging.indicator_code
     AND definition.source_id = {sql_literal(dataset.source_id)}
     AND definition.reference_year = {dataset.reference_year}
     AND definition.geography_level = 'IRIS'
    ON CONFLICT (indicator_definition_id, iris_id, reference_year)
        WHERE iris_id IS NOT NULL
    DO UPDATE SET
        value_numeric = EXCLUDED.value_numeric,
        value_text = EXCLUDED.value_text,
        unit = EXCLUDED.unit,
        source_id = EXCLUDED.source_id,
        is_imputed = EXCLUDED.is_imputed,
        calculation_version = EXCLUDED.calculation_version,
        metadata = EXCLUDED.metadata,
        updated_at = NOW();
    ANALYZE indicator_values;
    COMMIT;
    """
    subprocess.run(
        database_command("--set", "ON_ERROR_STOP=1"),
        input=script,
        check=True,
        text=True,
        env=database_environment(),
    )


def record_report(report: ImportReport) -> None:
    payload = json.dumps(asdict(report), ensure_ascii=False, separators=(",", ":"))
    statement = f"""
    INSERT INTO indicator_import_runs (
        dataset, source_url, source_id, reference_year, geography_year, started_at,
        finished_at, status, rows_read, rows_matched, rows_unmatched, values_imported,
        null_values, duplicate_values, error_count, report
    ) VALUES (
        {sql_literal(report.dataset)}, {sql_literal(report.source_url)},
        {sql_literal(report.source_id)}, {report.reference_year}, {report.geography_year},
        {sql_literal(report.started_at)}::timestamptz,
        {sql_literal(report.finished_at)}::timestamptz, {sql_literal(report.status)},
        {report.rows_read}, {report.rows_matched}, {report.rows_unmatched},
        {report.values_imported}, {report.null_values}, {report.duplicate_values},
        {report.error_count}, {sql_literal(payload)}::jsonb
    );
    """
    subprocess.run(
        database_command("--set", "ON_ERROR_STOP=1", "--command", statement),
        check=True,
        text=True,
        env=database_environment(),
    )


def run_import(dataset: Dataset) -> ImportReport:
    started = datetime.now(UTC)
    reports = Path(os.getenv("INSEE_REPORTS_DIR", "/data/reports/insee"))
    reports.mkdir(parents=True, exist_ok=True)
    values_file = reports / f"{dataset.name}-{dataset.reference_year}-values.csv"
    try:
        source = download_and_extract(dataset)
        rows_read, rows_matched, unmatched, values_written, null_values = write_long_values(
            dataset, source, values_file
        )
        existing = int(
            query(
                f"""
                SELECT COUNT(*) FROM indicator_values AS value
                JOIN indicator_definitions AS definition
                  ON definition.id = value.indicator_definition_id
                WHERE definition.source_id = {sql_literal(dataset.source_id)}
                  AND definition.reference_year = {dataset.reference_year}
                """
            )
            or "0"
        )
        bulk_upsert(dataset, values_file)
        report = ImportReport(
            dataset=dataset.name,
            source_id=dataset.source_id,
            source_url=dataset.source_url,
            reference_year=dataset.reference_year,
            geography_year=dataset.geography_year,
            rows_read=rows_read,
            rows_matched=rows_matched,
            rows_unmatched=len(unmatched),
            unmatched_iris_codes=unmatched,
            values_imported=values_written,
            null_values=null_values,
            duplicate_values=min(existing, values_written),
            error_count=0,
            status="succeeded",
            started_at=started.isoformat(),
            finished_at=datetime.now(UTC).isoformat(),
        )
    except Exception as error:
        report = ImportReport(
            dataset=dataset.name,
            source_id=dataset.source_id,
            source_url=dataset.source_url,
            reference_year=dataset.reference_year,
            geography_year=dataset.geography_year,
            rows_read=0,
            rows_matched=0,
            rows_unmatched=0,
            unmatched_iris_codes=[],
            values_imported=0,
            null_values=0,
            duplicate_values=0,
            error_count=1,
            status="failed",
            started_at=started.isoformat(),
            finished_at=datetime.now(UTC).isoformat(),
            error=str(error),
        )
        destination = reports / f"{dataset.name}-{dataset.reference_year}.json"
        destination.write_text(json.dumps(asdict(report), ensure_ascii=False, indent=2), encoding="utf-8")
        record_report(report)
        raise
    else:
        destination = reports / f"{dataset.name}-{dataset.reference_year}.json"
        destination.write_text(json.dumps(asdict(report), ensure_ascii=False, indent=2), encoding="utf-8")
        record_report(report)
        values_file.unlink(missing_ok=True)
        print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
        return report