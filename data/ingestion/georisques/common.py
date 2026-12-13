from __future__ import annotations

import json
import os
import subprocess
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

API_BASE_URL = "https://www.georisques.gouv.fr/api/v1"
HTTP_HEADERS = {"User-Agent": "quality-life-georisques-import/0.1"}


class GeorisquesSchemaError(ValueError):
    pass


@dataclass(frozen=True)
class RiskObservation:
    source_record_id: str
    code_insee: str
    commune_name: str
    category: str
    risk_code: str
    label: str
    seismic_zone: str | None


@dataclass
class ImportReport:
    source_code: str
    source_url: str
    reference_year: int
    commune_codes: list[str]
    rows_read: int
    rows_valid: int
    rows_rejected: int
    observations_loaded: int
    unmatched_observations: int
    status: str
    started_at: str
    finished_at: str
    error: str | None = None


def _required_string(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise GeorisquesSchemaError(f"{field} must be a non-empty string")
    return value.strip()


def category_from_risk_code(risk_code: str) -> str:
    if risk_code.startswith("1"):
        return "natural_risk"
    if risk_code.startswith("2"):
        return "technological_risk"
    raise GeorisquesSchemaError(f"Unsupported GASPAR risk family: {risk_code}")


def parse_response(payload: Any, expected_code_insee: str) -> list[RiskObservation]:
    if not isinstance(payload, dict):
        raise GeorisquesSchemaError("response must be an object")
    if payload.get("response_code") != 200:
        raise GeorisquesSchemaError(f"Géorisques response_code is {payload.get('response_code')!r}")
    data = payload.get("data")
    if not isinstance(data, list) or len(data) > 1:
        raise GeorisquesSchemaError("data must contain at most one commune")
    if not data:
        return []

    commune = data[0]
    if not isinstance(commune, dict):
        raise GeorisquesSchemaError("data[0] must be an object")
    code_insee = _required_string(commune.get("code_insee"), "code_insee")
    if code_insee != expected_code_insee:
        raise GeorisquesSchemaError(
            f"Expected commune {expected_code_insee}, received {code_insee}"
        )
    commune_name = _required_string(commune.get("libelle_commune"), "libelle_commune")
    details = commune.get("risques_detail")
    if not isinstance(details, list):
        raise GeorisquesSchemaError("risques_detail must be an array")

    observations: list[RiskObservation] = []
    seen_codes: set[str] = set()
    for index, detail in enumerate(details):
        if not isinstance(detail, dict):
            raise GeorisquesSchemaError(f"risques_detail[{index}] must be an object")
        risk_code = _required_string(detail.get("num_risque"), "num_risque")
        if risk_code in seen_codes:
            raise GeorisquesSchemaError(f"Duplicate GASPAR risk code: {risk_code}")
        seen_codes.add(risk_code)
        label = _required_string(detail.get("libelle_risque_long"), "libelle_risque_long")
        seismic_zone_value = detail.get("zone_sismicite")
        if seismic_zone_value is not None and not isinstance(seismic_zone_value, (str, int)):
            raise GeorisquesSchemaError("zone_sismicite must be null, a string, or an integer")
        seismic_zone = str(seismic_zone_value).strip() if seismic_zone_value is not None else None
        observations.append(
            RiskObservation(
                source_record_id=f"{code_insee}:{risk_code}",
                code_insee=code_insee,
                commune_name=commune_name,
                category=category_from_risk_code(risk_code),
                risk_code=risk_code,
                label=label,
                seismic_zone=seismic_zone or None,
            )
        )
    return observations


def sql_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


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
        database_command("--quiet", "--tuples-only", "--no-align", "--command", statement),
        check=True,
        text=True,
        capture_output=True,
        env=database_environment(),
    )
    return result.stdout.strip()


def configured_commune_codes(explicit_codes: list[str] | None = None) -> list[str]:
    if explicit_codes:
        codes = explicit_codes
    elif raw_codes := os.getenv("GEORISQUES_COMMUNE_CODES", "").strip():
        codes = raw_codes.split(",")
    else:
        output = query(
            """
            SELECT DISTINCT commune.insee_code
            FROM locations AS location
            JOIN communes AS commune ON commune.id = location.commune_id
            ORDER BY commune.insee_code
            """
        )
        codes = output.splitlines()
    normalized = sorted({_required_string(code, "commune code") for code in codes})
    if not normalized:
        raise ValueError(
            "No commune selected; save a resolved location or set GEORISQUES_COMMUNE_CODES"
        )
    if any(len(code) != 5 or not code.isalnum() for code in normalized):
        raise ValueError("Commune codes must contain exactly five alphanumeric characters")
    return normalized


def fetch_response(code_insee: str, refresh: bool = False) -> dict[str, Any]:
    raw_directory = Path(os.getenv("GEORISQUES_RAW_DIR", "/data/raw/georisques"))
    raw_directory.mkdir(parents=True, exist_ok=True)
    destination = raw_directory / f"gaspar-risques-{code_insee}.json"
    if destination.exists() and not refresh:
        payload = json.loads(destination.read_text(encoding="utf-8"))
    else:
        base_url = os.getenv("GEORISQUES_API_BASE_URL", API_BASE_URL).rstrip("/")
        url = f"{base_url}/gaspar/risques?{urllib.parse.urlencode({'code_insee': code_insee})}"
        request = urllib.request.Request(url, headers=HTTP_HEADERS)
        timeout = float(os.getenv("GEORISQUES_API_TIMEOUT_SECONDS", "30"))
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.load(response)
        temporary = destination.with_suffix(".part")
        temporary.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        temporary.replace(destination)
    if not isinstance(payload, dict):
        raise GeorisquesSchemaError("response must be an object")
    return payload


def register_source(reference_year: int, downloaded_at: str) -> int:
    source_url = f"{os.getenv('GEORISQUES_API_BASE_URL', API_BASE_URL).rstrip('/')}/gaspar/risques"
    metadata = json.dumps(
        {"scope": "commune", "retrieval": "API", "classification": "GASPAR"},
        separators=(",", ":"),
    )
    output = query(
        f"""
        INSERT INTO environmental_sources (
            source_code, provider, dataset_name, source_url, license,
            reference_year, downloaded_at, metadata
        ) VALUES (
            'GEORISQUES_GASPAR_V1', 'Ministère de la Transition écologique',
            'GASPAR - risques par commune', {sql_literal(source_url)},
            'Licence Ouverte Etalab 2.0', {reference_year},
            {sql_literal(downloaded_at)}::timestamptz, {sql_literal(metadata)}::jsonb
        )
        ON CONFLICT (source_code) DO UPDATE SET
            source_url = EXCLUDED.source_url,
            reference_year = EXCLUDED.reference_year,
            downloaded_at = EXCLUDED.downloaded_at,
            metadata = EXCLUDED.metadata,
            updated_at = NOW()
        RETURNING id;
        """
    )
    return int(output)


def start_import_run(source_id: int) -> int:
    return int(query(
        f"INSERT INTO environmental_import_runs (source_id, status) "
        f"VALUES ({source_id}, 'running') RETURNING id;"
    ))


def build_observation_upsert(source_id: int, observation: RiskObservation) -> str:
    metadata = json.dumps(
        {
            "code_insee": observation.code_insee,
            "commune_name": observation.commune_name,
            "risk_code": observation.risk_code,
            "seismic_zone": observation.seismic_zone,
            "scope": "commune",
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return f"""
    INSERT INTO environmental_observations (
        source_id, source_record_id, category, phenomenon, indicator, value_text,
        status, data_quality, method, original_classification, geometry, metadata
    )
    SELECT
        {source_id}, {sql_literal(observation.source_record_id)},
        {sql_literal(observation.category)}, {sql_literal(observation.label)},
        'GASPAR commune risk declaration', {sql_literal(observation.label)},
        'available', 'high', 'official_commune_declaration',
        {sql_literal(observation.risk_code)}, commune.geometry,
        {sql_literal(metadata)}::jsonb
    FROM communes AS commune
    WHERE commune.insee_code = {sql_literal(observation.code_insee)}
      AND commune.geometry IS NOT NULL
    ON CONFLICT (source_id, source_record_id) DO UPDATE SET
        category = EXCLUDED.category,
        phenomenon = EXCLUDED.phenomenon,
        indicator = EXCLUDED.indicator,
        value_text = EXCLUDED.value_text,
        status = EXCLUDED.status,
        data_quality = EXCLUDED.data_quality,
        method = EXCLUDED.method,
        original_classification = EXCLUDED.original_classification,
        geometry = EXCLUDED.geometry,
        metadata = EXCLUDED.metadata,
        updated_at = NOW();
    """


def synchronize_observations(
    source_id: int,
    commune_codes: list[str],
    observations: list[RiskObservation],
) -> tuple[int, int]:
    existing_codes = set(query(
        "SELECT insee_code FROM communes WHERE insee_code IN ("
        + ",".join(sql_literal(code) for code in commune_codes)
        + ") AND geometry IS NOT NULL"
    ).splitlines())
    unmatched = len(set(commune_codes) - existing_codes)
    statements = ["BEGIN;"]
    for code in commune_codes:
        statements.append(
            "DELETE FROM environmental_observations "
            f"WHERE source_id = {source_id} AND metadata->>'code_insee' = {sql_literal(code)};"
        )
    statements.extend(
        build_observation_upsert(source_id, observation)
        for observation in observations
        if observation.code_insee in existing_codes
    )
    statements.extend(["ANALYZE environmental_observations;", "COMMIT;"])
    subprocess.run(
        database_command("--set", "ON_ERROR_STOP=1"),
        input="\n".join(statements),
        check=True,
        text=True,
        env=database_environment(),
    )
    loaded = sum(item.code_insee in existing_codes for item in observations)
    return loaded, unmatched


def finish_import_run(source_id: int, run_id: int, report: ImportReport) -> None:
    payload = json.dumps(asdict(report), ensure_ascii=False, separators=(",", ":"))
    query(
        f"""
        UPDATE environmental_import_runs SET
            finished_at = {sql_literal(report.finished_at)}::timestamptz,
            status = {sql_literal(report.status)},
            rows_read = {report.rows_read}, rows_valid = {report.rows_valid},
            rows_rejected = {report.rows_rejected},
            observations_loaded = {report.observations_loaded},
            unmatched_observations = {report.unmatched_observations},
            report = {sql_literal(payload)}::jsonb
        WHERE id = {run_id} AND source_id = {source_id};
        """
    )


def write_report(report: ImportReport) -> None:
    reports = Path(os.getenv("GEORISQUES_REPORTS_DIR", "/data/reports/georisques"))
    reports.mkdir(parents=True, exist_ok=True)
    destination = reports / f"gaspar-{report.started_at[:10]}.json"
    destination.write_text(
        json.dumps(asdict(report), ensure_ascii=False, indent=2), encoding="utf-8"
    )


def run_import(
    explicit_codes: list[str] | None = None,
    refresh: bool = False,
    reference_year: int | None = None,
) -> ImportReport:
    started = datetime.now(UTC)
    year = reference_year or int(os.getenv("GEORISQUES_REFERENCE_YEAR", started.strftime("%Y")))
    source_url = f"{os.getenv('GEORISQUES_API_BASE_URL', API_BASE_URL).rstrip('/')}/gaspar/risques"
    codes = configured_commune_codes(explicit_codes)
    source_id = register_source(year, started.isoformat())
    run_id = start_import_run(source_id)
    observations: list[RiskObservation] = []
    try:
        for code in codes:
            observations.extend(parse_response(fetch_response(code, refresh), code))
        loaded, unmatched = synchronize_observations(source_id, codes, observations)
        report = ImportReport(
            source_code="GEORISQUES_GASPAR_V1",
            source_url=source_url,
            reference_year=year,
            commune_codes=codes,
            rows_read=len(observations),
            rows_valid=len(observations),
            rows_rejected=0,
            observations_loaded=loaded,
            unmatched_observations=unmatched,
            status="succeeded",
            started_at=started.isoformat(),
            finished_at=datetime.now(UTC).isoformat(),
        )
    except Exception as error:
        report = ImportReport(
            source_code="GEORISQUES_GASPAR_V1",
            source_url=source_url,
            reference_year=year,
            commune_codes=codes,
            rows_read=len(observations),
            rows_valid=len(observations),
            rows_rejected=1,
            observations_loaded=0,
            unmatched_observations=0,
            status="failed",
            started_at=started.isoformat(),
            finished_at=datetime.now(UTC).isoformat(),
            error=str(error),
        )
        write_report(report)
        finish_import_run(source_id, run_id, report)
        raise
    write_report(report)
    finish_import_run(source_id, run_id, report)
    print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
    return report