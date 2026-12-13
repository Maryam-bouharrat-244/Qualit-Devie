from decimal import Decimal

import pytest

from data.ingestion.dvf.geodvf import group_rows, parse_departments, to_lambert93


def lot(**overrides: str) -> dict[str, str]:
    row = {
        "id_mutation": "2025-1",
        "date_mutation": "2025-03-14",
        "nature_mutation": "Vente",
        "valeur_fonciere": "200000",
        "code_commune": "34301",
        "code_departement": "34",
        "id_parcelle": "34301000AB0001",
        "lot1_numero": "12",
        "type_local": "Appartement",
        "surface_reelle_bati": "50",
        "nombre_pieces_principales": "2",
        "code_nature_culture": "",
        "surface_terrain": "",
        "longitude": "3.6971",
        "latitude": "43.4028",
    }
    row.update(overrides)
    return row


def test_projects_paris_to_lambert93() -> None:
    x, y = to_lambert93(2.3522, 48.8566)
    assert abs(x - 652_470) < 300
    assert abs(y - 6_862_035) < 300


def test_groups_lots_into_one_apartment_sale() -> None:
    rows = [lot(), lot(type_local="Dépendance", surface_reelle_bati="", lot1_numero="40")]
    staged, rows_read, skipped = group_rows(rows)

    assert rows_read == 2 and skipped == 0
    assert len(staged) == 1
    sale = staged[0]
    assert sale[0] == "geodvf:2025-1"
    assert sale[4] == "apartment"
    assert Decimal(sale[7]) == Decimal("50")
    assert Decimal(sale[10]) == Decimal("4000.00")


def test_duplicate_land_use_lines_do_not_double_the_built_surface() -> None:
    house = dict(type_local="Maison", lot1_numero="", surface_reelle_bati="100", nombre_pieces_principales="4")
    rows = [
        lot(**house, code_nature_culture="S", surface_terrain="300"),
        lot(**house, code_nature_culture="J", surface_terrain="200"),
    ]
    staged, _, _ = group_rows(rows)

    assert staged[0][4] == "house"
    assert Decimal(staged[0][7]) == Decimal("100")
    assert Decimal(staged[0][8]) == Decimal("500")


def test_multi_unit_sales_have_no_price_per_sqm() -> None:
    staged, _, _ = group_rows([lot(), lot(lot1_numero="13", surface_reelle_bati="30")])

    assert staged[0][4] == "other"
    assert staged[0][10] == ""


def test_skips_non_sales_and_missing_coordinates() -> None:
    staged, _, skipped = group_rows(
        [lot(nature_mutation="Echange"), lot(id_mutation="2025-2", longitude="", latitude="")]
    )

    assert staged == [] and skipped == 2


def test_refuses_dvf_plus_departments() -> None:
    assert parse_departments("34, 60") == ["34", "60"]
    with pytest.raises(ValueError):
        parse_departments("34,75")
