"""Import géo-DVF (Etalab, one row per lot) for départements outside the DVF+ delivery."""

from __future__ import annotations

import csv
import gzip
import io
import math
import os
import urllib.request
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Iterable, Mapping

from data.ingestion.dvf.common import HTTP_HEADERS, Dataset, run_import

BASE_URL = "https://files.data.gouv.fr/geo-dvf/latest/csv/{year}/departements/{department}.csv.gz"
DEFAULT_YEARS = (2021, 2022, 2023, 2024, 2025)
# Covered by the DVF+ delivery; a géo-DVF run would delete those transactions.
DVF_PLUS_DEPARTMENTS = frozenset({"75", "77", "78", "91", "92", "93", "94", "95"})
STAGING_FIELDS = [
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
TYPE_CODES = {"apartment": "121", "house": "111", "land": "21", "other": "0"}

# Lambert-93 (EPSG:2154) on GRS80, IGN constants.
_E = 0.0818191910428158
_N = 0.7256077650532670
_C = 11754255.426096
_XS = 700000.0
_YS = 12655612.049876
_LON0 = math.radians(3.0)


def to_lambert93(longitude: float, latitude: float) -> tuple[float, float]:
    phi = math.radians(latitude)
    sin_phi = math.sin(phi)
    isometric = math.log(
        math.tan(math.pi / 4 + phi / 2) * ((1 - _E * sin_phi) / (1 + _E * sin_phi)) ** (_E / 2)
    )
    radius = _C * math.exp(-_N * isometric)
    gamma = _N * (math.radians(longitude) - _LON0)
    return _XS + radius * math.sin(gamma), _YS - radius * math.cos(gamma)


def _decimal(raw: str | None) -> Decimal:
    try:
        return Decimal((raw or "0").strip() or "0")
    except InvalidOperation:
        return Decimal("0")


@dataclass
class _Mutation:
    mutation_id: str
    mutation_date: str
    nature: str
    department_code: str
    sale_value: Decimal
    commune_codes: set[str] = field(default_factory=set)
    locals: dict[tuple[str, ...], tuple[str, Decimal, int]] = field(default_factory=dict)
    lands: dict[str, Decimal] = field(default_factory=dict)
    points: list[tuple[float, float]] = field(default_factory=list)


def _add_row(mutations: dict[str, _Mutation], row: Mapping[str, str]) -> None:
    mutation_id = row["id_mutation"].strip()
    mutation = mutations.get(mutation_id)
    if mutation is None:
        mutation = _Mutation(
            mutation_id=mutation_id,
            mutation_date=row["date_mutation"].strip(),
            nature=row["nature_mutation"].strip(),
            department_code=row["code_departement"].strip(),
            sale_value=_decimal(row["valeur_fonciere"]),
        )
        mutations[mutation_id] = mutation
    if row["code_commune"].strip():
        mutation.commune_codes.add(row["code_commune"].strip())
    local_type = row["type_local"].strip()
    if local_type in {"Appartement", "Maison"}:
        surface = _decimal(row["surface_reelle_bati"])
        rooms = int(_decimal(row["nombre_pieces_principales"]))
        # Built lots repeat once per land-use line; the key keeps one copy per lot.
        key = (row["id_parcelle"], local_type, row["lot1_numero"], str(surface), str(rooms))
        mutation.locals[key] = (local_type, surface, rooms)
    if row["id_parcelle"].strip() and row["surface_terrain"].strip():
        parcel = f"{row['id_parcelle']}|{row['code_nature_culture']}"
        mutation.lands[parcel] = _decimal(row["surface_terrain"])
    try:
        longitude, latitude = float(row["longitude"]), float(row["latitude"])
        mutation.points.append((longitude, latitude))
    except (TypeError, ValueError):
        pass


def _classify(mutation: _Mutation) -> tuple[str, Decimal | None, int]:
    apartments = [value for value in mutation.locals.values() if value[0] == "Appartement"]
    houses = [value for value in mutation.locals.values() if value[0] == "Maison"]
    if len(apartments) == 1 and not houses:
        _, surface, rooms = apartments[0]
        return "apartment", surface if surface > 0 else None, rooms
    if len(houses) == 1 and not apartments:
        _, surface, rooms = houses[0]
        return "house", surface if surface > 0 else None, rooms
    if not apartments and not houses and mutation.lands:
        return "land", None, 0
    return "other", None, 0


def group_rows(rows: Iterable[Mapping[str, str]]) -> tuple[list[list[str]], int, int]:
    """Return staging rows, number of source rows read and number of mutations skipped."""
    mutations: dict[str, _Mutation] = {}
    rows_read = 0
    for row in rows:
        rows_read += 1
        _add_row(mutations, row)

    staged: list[list[str]] = []
    skipped = 0
    for mutation in mutations.values():
        if mutation.nature != "Vente" or mutation.sale_value <= 0 or not mutation.points or not mutation.commune_codes:
            skipped += 1
            continue
        property_type, built_surface, rooms = _classify(mutation)
        price_per_sqm = (
            (mutation.sale_value / built_surface).quantize(Decimal("0.01")) if built_surface else None
        )
        if price_per_sqm is not None and price_per_sqm <= 0:
            price_per_sqm = None
        longitude = sum(point[0] for point in mutation.points) / len(mutation.points)
        latitude = sum(point[1] for point in mutation.points) / len(mutation.points)
        x, y = to_lambert93(longitude, latitude)
        staged.append(
            [
                f"geodvf:{mutation.mutation_id}",
                mutation.mutation_date,
                mutation.department_code,
                ",".join(sorted(mutation.commune_codes)),
                property_type,
                TYPE_CODES[property_type],
                str(mutation.sale_value),
                "" if built_surface is None else str(built_surface),
                str(sum(mutation.lands.values(), Decimal("0"))),
                str(rooms),
                "" if price_per_sqm is None else str(price_per_sqm),
                f"{x:.2f}",
                f"{y:.2f}",
            ]
        )
    return staged, rows_read, skipped


def _download(year: int, department: str) -> Path:
    raw_directory = Path(os.getenv("DVF_RAW_DIR", "/data/raw/dvf")) / "geodvf" / str(year)
    raw_directory.mkdir(parents=True, exist_ok=True)
    destination = raw_directory / f"{department}.csv.gz"
    if destination.exists():
        return destination
    temporary = destination.with_suffix(".part")
    request = urllib.request.Request(BASE_URL.format(year=year, department=department), headers=HTTP_HEADERS)
    with urllib.request.urlopen(request, timeout=180) as response, temporary.open("wb") as output:
        while chunk := response.read(1024 * 1024):
            output.write(chunk)
    temporary.replace(destination)
    return destination


def _read(path: Path) -> Iterable[Mapping[str, str]]:
    with gzip.open(path, "rb") as compressed:
        yield from csv.DictReader(io.TextIOWrapper(compressed, encoding="utf-8"))


def parse_departments(raw: str) -> list[str]:
    departments = [code.strip().upper() for code in raw.split(",") if code.strip()]
    if not departments:
        raise ValueError("DVF_GEO_DEPARTMENTS must list at least one département code")
    forbidden = sorted(set(departments) & DVF_PLUS_DEPARTMENTS)
    if forbidden:
        raise ValueError(f"Départements {forbidden} come from DVF+; géo-DVF would overwrite them")
    return departments


def stage_departments(departments: list[str], years: Iterable[int], destination: Path) -> tuple[int, int, int, int, int]:
    rows_read = rows_valid = rows_skipped = 0
    with destination.open("w", encoding="utf-8", newline="") as output_file:
        writer = csv.writer(output_file, delimiter=";")
        writer.writerow(STAGING_FIELDS)
        for department in departments:
            # All years of a département go in one run: the upsert prunes missing mutations per département.
            for year in years:
                staged, read, skipped = group_rows(_read(_download(year, department)))
                writer.writerows(staged)
                rows_read += read
                rows_valid += len(staged)
                rows_skipped += skipped
    return rows_read, rows_valid, rows_skipped, 0, 0


def main() -> None:
    departments = parse_departments(os.getenv("DVF_GEO_DEPARTMENTS", ""))
    years = tuple(int(year) for year in os.getenv("DVF_GEO_YEARS", ",".join(map(str, DEFAULT_YEARS))).split(","))
    dataset = Dataset(
        name=f"geo-dvf-{'-'.join(departments).lower()}",
        source_url=BASE_URL.format(year="{year}", department="{department}"),
        archive_name="",
        reference_year=max(years),
        geography_year=2026,
    )
    run_import(dataset, stage=lambda destination: stage_departments(departments, years, destination))


if __name__ == "__main__":
    main()
