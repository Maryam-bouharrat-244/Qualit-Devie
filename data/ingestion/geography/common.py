from __future__ import annotations

import json
import hashlib
import os
import re
import shutil
import subprocess
import urllib.request
import zipfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Mapping, Sequence
from urllib.parse import urlparse
from xml.etree import ElementTree

TARGET_SRID = 2154
IDENTIFIER_PATTERN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
HTTP_HEADERS = {
    "User-Agent": "quality-life-geography-import/0.1",
    "Accept": "application/atom+xml, application/octet-stream, application/x-7z-compressed",
}


@dataclass(frozen=True)
class ImportSpec:
    dataset: str
    target_table: str
    staging_table: str
    reference_year: int
    resource_url: str
    source_file_environment: str
    layer_candidates: tuple[str, ...]
    field_candidates: Mapping[str, tuple[str, ...]]
    code_field: str
    name_field: str
    parent_table: str | None = None
    parent_source_field: str | None = None
    parent_target_field: str | None = None
    parent_id_column: str | None = None
    expected_md5: str | None = None
    parent_spatial_fallback: bool = False


@dataclass
class ImportReport:
    dataset: str
    source_url: str
    source_file: str
    layer: str
    reference_year: int
    source_count: int
    imported_count: int
    null_geometry_count: int
    empty_geometry_count: int
    invalid_geometry_count: int
    repaired_geometry_count: int
    started_at: str
    finished_at: str
    status: str = "succeeded"
    error: str | None = None


def run(command: Sequence[str], *, capture_output: bool = False) -> str:
    result = subprocess.run(
        command,
        check=True,
        text=True,
        capture_output=capture_output,
    )
    return result.stdout if capture_output else ""


def database_connection() -> str:
    values = {
        "host": os.getenv("POSTGRES_HOST", "db"),
        "port": os.getenv("POSTGRES_PORT", "5432"),
        "dbname": os.environ["POSTGRES_DB"],
        "user": os.environ["POSTGRES_USER"],
        "password": os.environ["POSTGRES_PASSWORD"],
    }
    return "PG:" + " ".join(f"{key}='{value.replace(chr(39), chr(39) * 2)}'" for key, value in values.items())


def psql_environment() -> dict[str, str]:
    environment = os.environ.copy()
    environment["PGPASSWORD"] = os.environ["POSTGRES_PASSWORD"]
    return environment


def execute_sql(statement: str, *, capture_output: bool = False) -> str:
    command = [
        "psql",
        "--host",
        os.getenv("POSTGRES_HOST", "db"),
        "--port",
        os.getenv("POSTGRES_PORT", "5432"),
        "--username",
        os.environ["POSTGRES_USER"],
        "--dbname",
        os.environ["POSTGRES_DB"],
        "--set",
        "ON_ERROR_STOP=1",
        "--no-psqlrc",
    ]
    if capture_output:
        command.extend(["--tuples-only", "--no-align"])
    command.extend(["--command", statement])
    result = subprocess.run(
        command,
        check=True,
        text=True,
        capture_output=capture_output,
        env=psql_environment(),
    )
    return result.stdout.strip() if capture_output else ""


def sql_identifier(value: str) -> str:
    if not IDENTIFIER_PATTERN.fullmatch(value):
        raise ValueError(f"Unsafe SQL identifier: {value}")
    return f'"{value}"'


def sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def resolve_download_url(resource_url: str) -> str:
    request = urllib.request.Request(resource_url, headers=HTTP_HEADERS)
    with urllib.request.urlopen(request, timeout=30) as response:
        document = ElementTree.parse(response)
    for element in document.iter():
        if element.tag.endswith("link"):
            href = element.attrib.get("href", "")
            if "/telechargement/download/" in href:
                return href
    raise RuntimeError(f"No archive link found in official resource: {resource_url}")


def download_source(spec: ImportSpec, raw_directory: Path) -> tuple[Path, str]:
    configured_file = os.getenv(spec.source_file_environment)
    if configured_file:
        source = Path(configured_file).resolve()
        if not source.is_file():
            raise FileNotFoundError(source)
        return source, source.as_uri()

    download_url = resolve_download_url(spec.resource_url)
    filename = Path(urlparse(download_url).path).name
    destination = raw_directory / filename
    if not destination.exists():
        temporary = destination.with_suffix(destination.suffix + ".part")
        request = urllib.request.Request(download_url, headers=HTTP_HEADERS)
        with urllib.request.urlopen(request, timeout=120) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output)
        temporary.replace(destination)
    return destination, download_url


def extract_archive(archive: Path, extraction_directory: Path) -> Path:
    extraction_directory.mkdir(parents=True, exist_ok=True)
    marker = extraction_directory / ".complete"
    if not marker.exists():
        if archive.suffix.casefold() == ".zip":
            with zipfile.ZipFile(archive) as source:
                source.extractall(extraction_directory)
        elif archive.suffix.casefold() == ".7z":
            run(["7z", "x", "-y", f"-o{extraction_directory}", str(archive)])
        else:
            return archive
        marker.touch()
    return extraction_directory


def verify_checksum(source: Path, expected_md5: str | None) -> None:
    if expected_md5 is None:
        return
    digest = hashlib.md5(usedforsecurity=False)
    with source.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    if digest.hexdigest().casefold() != expected_md5.casefold():
        raise RuntimeError(f"Checksum mismatch for {source.name}")


def list_layers(dataset: Path) -> list[str]:
    output = run(["ogrinfo", "-ro", "-q", str(dataset)], capture_output=True)
    return [match.group(1).strip() for match in re.finditer(r"^\d+:\s+([^\r\n(]+)", output, re.MULTILINE)]


def find_dataset(root: Path, layer_candidates: Sequence[str]) -> tuple[Path, str]:
    files = [root] if root.is_file() else sorted(root.rglob("*.gpkg")) + sorted(root.rglob("*.shp"))
    expected = {candidate.casefold() for candidate in layer_candidates}
    available_layers: list[tuple[Path, str, str]] = []
    for dataset in files:
        for layer in list_layers(dataset):
            normalized = layer.casefold().replace("-", "_").replace(" ", "_")
            available_layers.append((dataset, layer, normalized))
            if normalized in expected:
                return dataset, layer
    for dataset, layer, normalized in available_layers:
        if any(candidate in normalized for candidate in expected):
            return dataset, layer
    raise RuntimeError(f"No expected layer {sorted(expected)} found under {root}")


def inspect_fields(dataset: Path, layer: str) -> list[str]:
    payload = json.loads(
        run(["ogrinfo", "-ro", "-so", "-json", str(dataset), layer], capture_output=True)
    )
    layers = payload.get("layers", [])
    if not layers:
        raise RuntimeError(f"Layer {layer} has no metadata")
    return [field["name"] for field in layers[0].get("fields", [])]


def resolve_fields(available: Sequence[str], candidates: Mapping[str, Sequence[str]]) -> dict[str, str]:
    by_normalized_name = {name.casefold(): name for name in available}
    resolved: dict[str, str] = {}
    for canonical_name, alternatives in candidates.items():
        match = next(
            (by_normalized_name[name.casefold()] for name in alternatives if name.casefold() in by_normalized_name),
            None,
        )
        if match is None:
            raise RuntimeError(
                f"Missing field {canonical_name}; expected one of {alternatives}, found {available}"
            )
        resolved[canonical_name] = match
    return resolved


def load_staging(dataset: Path, layer: str, staging_table: str, fields: Sequence[str]) -> None:
    run(
        [
            "ogr2ogr",
            "-f",
            "PostgreSQL",
            database_connection(),
            str(dataset),
            layer,
            "-overwrite",
            "-nln",
            staging_table,
            "-lco",
            "GEOMETRY_NAME=geometry",
            "-t_srs",
            f"EPSG:{TARGET_SRID}",
            "-nlt",
            "PROMOTE_TO_MULTI",
            "-select",
            ",".join(fields),
        ]
    )


def geometry_expression(alias: str = "source") -> str:
    geometry = f"ST_Force2D({alias}.geometry)"
    return f"""ST_Multi(ST_CollectionExtract(
        CASE WHEN ST_IsValid({geometry}) THEN {geometry} ELSE ST_MakeValid({geometry}) END,
        3
    ))"""


def build_upsert_sql(spec: ImportSpec, fields: Mapping[str, str]) -> str:
    staging = sql_identifier(spec.staging_table)
    target = sql_identifier(spec.target_table)
    code = f"source.{sql_identifier(fields[spec.code_field])}::text"
    name = f"source.{sql_identifier(fields[spec.name_field])}::text"
    cleaned_geometry = geometry_expression()
    parent_join = ""
    parent_column = ""
    parent_value = ""
    if spec.parent_table:
        assert spec.parent_source_field and spec.parent_target_field and spec.parent_id_column
        parent_code = f"source.{sql_identifier(fields[spec.parent_source_field])}::text"
        if spec.parent_spatial_fallback:
            parent_join = f"""
                JOIN LATERAL (
                    SELECT candidate.id
                    FROM {sql_identifier(spec.parent_table)} AS candidate
                    WHERE candidate.{sql_identifier(spec.parent_target_field)} = {parent_code}
                       OR (
                           candidate.geometry IS NOT NULL
                           AND ST_Covers(
                               candidate.geometry,
                               ST_PointOnSurface({cleaned_geometry})
                           )
                       )
                    ORDER BY
                        (candidate.{sql_identifier(spec.parent_target_field)} = {parent_code}) DESC,
                        ST_Area(candidate.geometry),
                        candidate.{sql_identifier(spec.parent_target_field)}
                    LIMIT 1
                ) AS parent ON TRUE
            """
        else:
            parent_join = (
                f"JOIN {sql_identifier(spec.parent_table)} AS parent ON "
                f"parent.{sql_identifier(spec.parent_target_field)} = {parent_code}"
            )
        parent_column = f"{sql_identifier(spec.parent_id_column)}, "
        parent_value = "parent.id, "

    target_code = "insee_code" if spec.target_table == "communes" else "code_iris" if spec.target_table == "iris" else "code"
    conflict_updates = [
        f"name = EXCLUDED.name",
        f"geometry = EXCLUDED.geometry",
        f"reference_year = EXCLUDED.reference_year",
        f"updated_at = NOW()",
    ]
    if spec.parent_id_column:
        conflict_updates.insert(0, f"{spec.parent_id_column} = EXCLUDED.{spec.parent_id_column}")

    return f"""
        INSERT INTO {target} ({parent_column}{sql_identifier(target_code)}, name, geometry, reference_year)
        SELECT
            {parent_value}BTRIM({code}),
            BTRIM({name}),
            {cleaned_geometry},
            {spec.reference_year}
        FROM {staging} AS source
        {parent_join}
        WHERE source.geometry IS NOT NULL
          AND NOT ST_IsEmpty(source.geometry)
          AND NOT ST_IsEmpty({cleaned_geometry})
          AND NULLIF(BTRIM({code}), '') IS NOT NULL
        ON CONFLICT ({sql_identifier(target_code)}) DO UPDATE SET
            {', '.join(conflict_updates)};
        ANALYZE {target};
    """


def staging_metrics(staging_table: str) -> tuple[int, int, int, int]:
    staging = sql_identifier(staging_table)
    output = execute_sql(
        f"""
        SELECT
            COUNT(*),
            COUNT(*) FILTER (WHERE geometry IS NULL),
            COUNT(*) FILTER (WHERE geometry IS NOT NULL AND ST_IsEmpty(geometry)),
            COUNT(*) FILTER (WHERE geometry IS NOT NULL AND NOT ST_IsEmpty(geometry) AND NOT ST_IsValid(geometry))
        FROM {staging};
        """,
        capture_output=True,
    )
    return tuple(int(value) for value in output.split("|"))  # type: ignore[return-value]


def target_count(spec: ImportSpec) -> int:
    return int(
        execute_sql(
            f"SELECT COUNT(*) FROM {sql_identifier(spec.target_table)} WHERE reference_year = {spec.reference_year};",
            capture_output=True,
        )
    )


def write_report(report: ImportReport, reports_directory: Path) -> None:
    reports_directory.mkdir(parents=True, exist_ok=True)
    destination = reports_directory / f"{report.dataset}-{report.reference_year}.json"
    destination.write_text(json.dumps(asdict(report), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def record_report(report: ImportReport) -> None:
    payload = json.dumps(asdict(report), ensure_ascii=False)
    execute_sql(
        f"""
        INSERT INTO geography_import_runs (
            dataset, source_url, reference_year, started_at, finished_at, status,
            imported_count, invalid_geometry_count, repaired_geometry_count,
            empty_geometry_count, report
        ) VALUES (
            {sql_literal(report.dataset)},
            {sql_literal(report.source_url)},
            {report.reference_year},
            {sql_literal(report.started_at)}::timestamptz,
            {sql_literal(report.finished_at)}::timestamptz,
            {sql_literal(report.status)},
            {report.imported_count},
            {report.invalid_geometry_count},
            {report.repaired_geometry_count},
            {report.empty_geometry_count},
            {sql_literal(payload)}::jsonb
        );
        """
    )


def run_import(spec: ImportSpec) -> ImportReport:
    started_at = datetime.now(UTC)
    raw_directory = Path(os.getenv("GEOGRAPHY_RAW_DIR", "/data/raw"))
    reports_directory = Path(os.getenv("GEOGRAPHY_REPORTS_DIR", "/data/reports"))
    raw_directory.mkdir(parents=True, exist_ok=True)
    try:
        archive, source_url = download_source(spec, raw_directory)
        verify_checksum(archive, spec.expected_md5)
        extracted = extract_archive(archive, raw_directory / archive.stem)
        dataset, layer = find_dataset(extracted, spec.layer_candidates)
        resolved_fields = resolve_fields(inspect_fields(dataset, layer), spec.field_candidates)

        try:
            load_staging(dataset, layer, spec.staging_table, list(resolved_fields.values()))
            source_count, null_count, empty_count, invalid_count = staging_metrics(spec.staging_table)
            execute_sql(build_upsert_sql(spec, resolved_fields))
            imported_count = target_count(spec)
            if imported_count != source_count:
                raise RuntimeError(
                    f"Import count mismatch for {spec.dataset}: "
                    f"source={source_count}, target={imported_count}"
                )
        finally:
            execute_sql(f"DROP TABLE IF EXISTS {sql_identifier(spec.staging_table)};")

        report = ImportReport(
            dataset=spec.dataset,
            source_url=source_url,
            source_file=str(archive),
            layer=layer,
            reference_year=spec.reference_year,
            source_count=source_count,
            imported_count=imported_count,
            null_geometry_count=null_count,
            empty_geometry_count=empty_count,
            invalid_geometry_count=invalid_count,
            repaired_geometry_count=invalid_count,
            started_at=started_at.isoformat(),
            finished_at=datetime.now(UTC).isoformat(),
        )
    except Exception as error:
        report = ImportReport(
            dataset=spec.dataset,
            source_url=spec.resource_url,
            source_file="",
            layer="",
            reference_year=spec.reference_year,
            source_count=0,
            imported_count=0,
            null_geometry_count=0,
            empty_geometry_count=0,
            invalid_geometry_count=0,
            repaired_geometry_count=0,
            started_at=started_at.isoformat(),
            finished_at=datetime.now(UTC).isoformat(),
            status="failed",
            error=str(error),
        )
        write_report(report, reports_directory)
        record_report(report)
        raise
    else:
        write_report(report, reports_directory)
        record_report(report)
        print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
        return report