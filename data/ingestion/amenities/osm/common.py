from __future__ import annotations

import json
import os
import subprocess
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
HTTP_HEADERS = {"User-Agent": "quality-life-amenities-import/0.1"}
SOURCE = "OPENSTREETMAP"
LICENSE = "ODbL 1.0 (© OpenStreetMap contributors)"

# Ordered rules mapping OSM tags to our (category, subcategory) taxonomy.
# Each rule: (tag_key, tag_value_or_None, category, subcategory). A value of
# None matches any value for that key. The first matching rule wins.
TAG_RULES: tuple[tuple[str, str | None, str, str], ...] = (
    ("highway", "bus_stop", "transport", "bus"),
    ("railway", "tram_stop", "transport", "tram"),
    ("railway", "subway_entrance", "transport", "metro"),
    ("railway", "station", "transport", "train"),
    ("railway", "halt", "transport", "train"),
    ("amenity", "bicycle_rental", "transport", "bike_station"),
    ("amenity", "parking", "transport", "parking"),
    ("amenity", "kindergarten", "education", "kindergarten"),
    ("amenity", "school", "education", "school"),
    ("amenity", "university", "education", "university"),
    ("amenity", "hospital", "health", "hospital"),
    ("amenity", "clinic", "health", "clinic"),
    ("amenity", "pharmacy", "health", "pharmacy"),
    ("amenity", "doctors", "health", "doctor"),
    ("amenity", "dentist", "health", "dentist"),
    ("shop", "supermarket", "food", "supermarket"),
    ("shop", "convenience", "food", "grocery"),
    ("shop", "grocery", "food", "grocery"),
    ("shop", "bakery", "food", "bakery"),
    ("shop", "butcher", "food", "butcher"),
    ("amenity", "marketplace", "food", "market"),
    ("amenity", "restaurant", "food", "restaurant"),
    ("amenity", "cafe", "food", "cafe"),
    ("amenity", "bank", "services", "bank"),
    ("amenity", "post_office", "services", "post_office"),
    ("amenity", "police", "services", "police"),
    ("amenity", "fire_station", "services", "fire_station"),
    ("amenity", "townhall", "services", "town_hall"),
    ("leisure", "park", "leisure", "park"),
    ("leisure", "garden", "leisure", "park"),
    ("leisure", "sports_centre", "leisure", "sports_center"),
    ("leisure", "swimming_pool", "leisure", "swimming_pool"),
    ("amenity", "library", "leisure", "library"),
    ("amenity", "cinema", "leisure", "cinema"),
    ("amenity", "theatre", "leisure", "theatre"),
)


class OverpassSchemaError(ValueError):
    pass


@dataclass(frozen=True)
class Amenity:
    source_id: str
    category: str
    subcategory: str
    name: str | None
    address: str | None
    postcode: str | None
    city: str | None
    latitude: float
    longitude: float
    website: str | None
    phone: str | None
    opening_hours: str | None
    osm_timestamp: str | None
    commune_code: str


@dataclass
class ImportReport:
    source: str
    dataset: str
    commune_codes: list[str]
    rows_read: int
    rows_valid: int
    rows_rejected: int
    amenities_loaded: int
    categories: dict[str, int]
    status: str
    started_at: str
    finished_at: str
    error: str | None = None


# OSM tags metro and tram stations as railway=station plus a station=* refinement.
STATION_KIND_SUBCATEGORIES = {"subway": "metro", "light_rail": "tram", "tram": "tram"}


def classify(tags: dict[str, Any]) -> tuple[str, str] | None:
    if tags.get("railway") in ("station", "halt"):
        refined = STATION_KIND_SUBCATEGORIES.get(str(tags.get("station", "")))
        if refined is not None:
            return "transport", refined
    for key, value, category, subcategory in TAG_RULES:
        if key in tags and (value is None or tags[key] == value):
            return category, subcategory
    return None


def _coordinates(element: dict[str, Any]) -> tuple[float, float] | None:
    if "lat" in element and "lon" in element:
        return float(element["lat"]), float(element["lon"])
    center = element.get("center")
    if isinstance(center, dict) and "lat" in center and "lon" in center:
        return float(center["lat"]), float(center["lon"])
    return None


def _compose_address(tags: dict[str, Any]) -> str | None:
    number = tags.get("addr:housenumber")
    street = tags.get("addr:street")
    if street and number:
        return f"{number} {street}"
    return street or None


# Mirrors the VARCHAR lengths of the amenities table (migration 009).
COLUMN_LIMITS = {"name": 255, "address": 500, "postcode": 10, "city": 255, "website": 500, "phone": 50}


def _bounded(value: Any, field: str) -> str | None:
    if not isinstance(value, str):
        return None
    stripped = value.strip()
    if not stripped or len(stripped) > COLUMN_LIMITS[field]:
        return None
    return stripped


def parse_elements(payload: Any, commune_code: str) -> tuple[list[Amenity], int]:
    if not isinstance(payload, dict) or not isinstance(payload.get("elements"), list):
        raise OverpassSchemaError("Overpass payload must contain an 'elements' array")
    elements = payload["elements"]
    amenities: list[Amenity] = []
    seen: set[str] = set()
    for element in elements:
        if not isinstance(element, dict):
            continue
        tags = element.get("tags")
        if not isinstance(tags, dict):
            continue
        classification = classify(tags)
        if classification is None:
            continue
        coordinates = _coordinates(element)
        if coordinates is None:
            continue
        source_id = f"{element.get('type')}/{element.get('id')}"
        if source_id in seen:
            continue
        seen.add(source_id)
        category, subcategory = classification
        latitude, longitude = coordinates
        amenities.append(
            Amenity(
                source_id=source_id,
                category=category,
                subcategory=subcategory,
                name=_bounded(tags.get("name"), "name"),
                address=_bounded(_compose_address(tags), "address"),
                postcode=_bounded(tags.get("addr:postcode"), "postcode"),
                city=_bounded(tags.get("addr:city"), "city"),
                latitude=latitude,
                longitude=longitude,
                website=_bounded(tags.get("website") or tags.get("contact:website"), "website"),
                phone=_bounded(tags.get("phone") or tags.get("contact:phone"), "phone"),
                opening_hours=tags.get("opening_hours"),
                osm_timestamp=element.get("timestamp"),
                commune_code=commune_code,
            )
        )
    rejected = len(elements) - len(amenities)
    return amenities, max(rejected, 0)


def build_overpass_query(commune_code: str, timeout_seconds: int) -> str:
    return (
        f"[out:json][timeout:{timeout_seconds}];"
        f'area["boundary"="administrative"]["ref:INSEE"="{commune_code}"]->.a;'
        "("
        'node["amenity"](area.a);way["amenity"](area.a);'
        'node["shop"](area.a);way["shop"](area.a);'
        'node["leisure"](area.a);way["leisure"](area.a);'
        'node["railway"](area.a);'
        'node["highway"="bus_stop"](area.a);'
        ");"
        "out center tags meta;"
    )


def sql_literal(value: str | None) -> str:
    if value is None:
        return "NULL"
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
    ] + list(arguments)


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
    elif raw := os.getenv("AMENITIES_COMMUNE_CODES", "").strip():
        codes = raw.split(",")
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
    normalized = sorted({code.strip() for code in codes if code.strip()})
    if not normalized:
        raise ValueError(
            "No commune selected; save a resolved location or set AMENITIES_COMMUNE_CODES"
        )
    if any(len(code) != 5 or not code.isalnum() for code in normalized):
        raise ValueError("Commune codes must contain exactly five alphanumeric characters")
    return normalized


def overpass_urls() -> list[str]:
    configured = os.getenv("OSM_OVERPASS_URLS", "").strip()
    if configured:
        urls = [url.strip() for url in configured.split(",") if url.strip()]
        if urls:
            return list(dict.fromkeys(urls))
    return [os.getenv("OSM_OVERPASS_URL", OVERPASS_URL)]


def fetch_overpass(commune_code: str, refresh: bool = False) -> dict[str, Any]:
    raw_directory = Path(os.getenv("OSM_RAW_DIR", "/data/raw/amenities/osm"))
    raw_directory.mkdir(parents=True, exist_ok=True)
    destination = raw_directory / f"overpass-{commune_code}.json"
    if destination.exists() and not refresh:
        return json.loads(destination.read_text(encoding="utf-8"))
    timeout = int(os.getenv("OSM_API_TIMEOUT_SECONDS", "180"))
    body = build_overpass_query(commune_code, timeout).encode("utf-8")
    failures: list[str] = []
    payload: dict[str, Any] | None = None
    for url in overpass_urls():
        request = urllib.request.Request(url, data=body, headers=HTTP_HEADERS, method="POST")
        try:
            with urllib.request.urlopen(request, timeout=timeout + 30) as response:
                candidate = json.load(response)
            if not isinstance(candidate, dict):
                raise OverpassSchemaError("Overpass response must be a JSON object")
            payload = candidate
            break
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError, ValueError) as error:
            failures.append(f"{url}: {error}")
    if payload is None:
        raise RuntimeError("All configured Overpass endpoints failed: " + "; ".join(failures))
    temporary = destination.with_suffix(".part")
    temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    temporary.replace(destination)
    return payload


def build_amenity_upsert(amenity: Amenity, reference_date: date) -> str:
    metadata = json.dumps(
        {
            "commune": amenity.commune_code,
            "osm_timestamp": amenity.osm_timestamp,
            "osm_type": amenity.source_id.split("/", 1)[0],
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    opening_hours = (
        sql_literal(json.dumps({"raw": amenity.opening_hours}, ensure_ascii=False)) + "::jsonb"
        if amenity.opening_hours
        else "NULL"
    )
    return f"""
    INSERT INTO amenities (
        source, source_id, category, subcategory, name, address, postcode, city,
        latitude, longitude, geometry, opening_hours, website, phone, metadata, reference_date
    ) VALUES (
        '{SOURCE}', {sql_literal(amenity.source_id)}, {sql_literal(amenity.category)},
        {sql_literal(amenity.subcategory)}, {sql_literal(amenity.name)},
        {sql_literal(amenity.address)}, {sql_literal(amenity.postcode)},
        {sql_literal(amenity.city)}, {amenity.latitude}, {amenity.longitude},
        ST_Transform(ST_SetSRID(ST_MakePoint({amenity.longitude}, {amenity.latitude}), 4326), 2154),
        {opening_hours}, {sql_literal(amenity.website)}, {sql_literal(amenity.phone)},
        {sql_literal(metadata)}::jsonb, {sql_literal(reference_date.isoformat())}::date
    )
    ON CONFLICT (source, source_id) DO UPDATE SET
        category = EXCLUDED.category,
        subcategory = EXCLUDED.subcategory,
        name = EXCLUDED.name,
        address = EXCLUDED.address,
        postcode = EXCLUDED.postcode,
        city = EXCLUDED.city,
        latitude = EXCLUDED.latitude,
        longitude = EXCLUDED.longitude,
        geometry = EXCLUDED.geometry,
        opening_hours = EXCLUDED.opening_hours,
        website = EXCLUDED.website,
        phone = EXCLUDED.phone,
        metadata = EXCLUDED.metadata,
        reference_date = EXCLUDED.reference_date,
        updated_at = NOW();
    """


def load_amenities(amenities: list[Amenity], reference_date: date) -> None:
    if not amenities:
        return
    statements = ["BEGIN;"]
    statements.extend(build_amenity_upsert(amenity, reference_date) for amenity in amenities)
    statements.extend(["ANALYZE amenities;", "COMMIT;"])
    subprocess.run(
        database_command("--set", "ON_ERROR_STOP=1"),
        input="\n".join(statements),
        check=True,
        text=True,
        env=database_environment(),
    )


def record_run(report: ImportReport) -> None:
    payload = json.dumps(asdict(report), ensure_ascii=False, separators=(",", ":"))
    categories = json.dumps(report.categories, ensure_ascii=False, separators=(",", ":"))
    query(
        f"""
        INSERT INTO amenity_import_runs (
            source, dataset, started_at, finished_at, status, rows_read, rows_valid,
            rows_rejected, amenities_loaded, report
        ) VALUES (
            '{SOURCE}', {sql_literal(report.dataset)},
            {sql_literal(report.started_at)}::timestamptz,
            {sql_literal(report.finished_at)}::timestamptz, {sql_literal(report.status)},
            {report.rows_read}, {report.rows_valid}, {report.rows_rejected},
            {report.amenities_loaded},
            jsonb_set({sql_literal(payload)}::jsonb, '{{categories}}', {sql_literal(categories)}::jsonb)
        );
        """
    )


def write_report(report: ImportReport) -> None:
    reports = Path(os.getenv("OSM_REPORTS_DIR", "/data/reports/amenities"))
    reports.mkdir(parents=True, exist_ok=True)
    destination = reports / f"osm-{report.started_at[:10]}.json"
    destination.write_text(json.dumps(asdict(report), ensure_ascii=False, indent=2), encoding="utf-8")


def run_import(explicit_codes: list[str] | None = None, refresh: bool = False) -> ImportReport:
    started = datetime.now(UTC)
    reference_date = started.date()
    codes = configured_commune_codes(explicit_codes)
    all_amenities: list[Amenity] = []
    rows_read = 0
    rows_rejected = 0
    try:
        for code in codes:
            payload = fetch_overpass(code, refresh)
            amenities, rejected = parse_elements(payload, code)
            rows_read += len(payload.get("elements", []))
            rows_rejected += rejected
            all_amenities.extend(amenities)
        load_amenities(all_amenities, reference_date)
        categories: dict[str, int] = {}
        for amenity in all_amenities:
            categories[amenity.category] = categories.get(amenity.category, 0) + 1
        report = ImportReport(
            source=SOURCE,
            dataset="OpenStreetMap amenities (Overpass)",
            commune_codes=codes,
            rows_read=rows_read,
            rows_valid=len(all_amenities),
            rows_rejected=rows_rejected,
            amenities_loaded=len(all_amenities),
            categories=categories,
            status="succeeded",
            started_at=started.isoformat(),
            finished_at=datetime.now(UTC).isoformat(),
        )
    except Exception as error:
        report = ImportReport(
            source=SOURCE,
            dataset="OpenStreetMap amenities (Overpass)",
            commune_codes=codes,
            rows_read=rows_read,
            rows_valid=len(all_amenities),
            rows_rejected=rows_rejected,
            amenities_loaded=0,
            categories={},
            status="failed",
            started_at=started.isoformat(),
            finished_at=datetime.now(UTC).isoformat(),
            error=str(error),
        )
        write_report(report)
        record_run(report)
        raise
    write_report(report)
    record_run(report)
    print(json.dumps(asdict(report), ensure_ascii=False, indent=2))
    return report
