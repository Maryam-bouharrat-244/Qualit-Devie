from datetime import date

import pytest

from data.ingestion.amenities.osm.common import (
    build_amenity_upsert,
    build_overpass_query,
    classify,
    configured_commune_codes,
    overpass_urls,
    parse_elements,
)

SAMPLE_PAYLOAD = {
    "version": 0.6,
    "elements": [
        {
            "type": "node",
            "id": 1,
            "lat": 48.8566,
            "lon": 2.3522,
            "timestamp": "2026-01-02T10:00:00Z",
            "tags": {"amenity": "pharmacy", "name": "Pharmacie Centrale", "addr:city": "Paris"},
        },
        {
            "type": "way",
            "id": 2,
            "center": {"lat": 48.857, "lon": 2.35},
            "tags": {"leisure": "park", "name": "Square"},
        },
        {
            "type": "node",
            "id": 3,
            "lat": 48.85,
            "lon": 2.34,
            "tags": {"highway": "bus_stop", "name": "Hôtel de Ville"},
        },
        {
            "type": "node",
            "id": 4,
            "lat": 48.86,
            "lon": 2.36,
            "tags": {"amenity": "bench"},
        },
        {
            "type": "node",
            "id": 5,
            "tags": {"amenity": "pharmacy", "name": "Sans coordonnées"},
        },
    ],
}


def test_classify_maps_known_tags_and_ignores_unknown() -> None:
    assert classify({"amenity": "pharmacy"}) == ("health", "pharmacy")
    assert classify({"shop": "supermarket"}) == ("food", "supermarket")
    assert classify({"highway": "bus_stop"}) == ("transport", "bus")
    assert classify({"leisure": "park"}) == ("leisure", "park")
    assert classify({"amenity": "bench"}) is None


def test_classify_refines_railway_stations_by_kind() -> None:
    assert classify({"railway": "station", "station": "subway"}) == ("transport", "metro")
    assert classify({"railway": "station", "station": "light_rail"}) == ("transport", "tram")
    assert classify({"railway": "station"}) == ("transport", "train")
    assert classify({"railway": "halt", "station": "train"}) == ("transport", "train")


def test_parse_elements_keeps_mapped_geolocated_objects_only() -> None:
    amenities, rejected = parse_elements(SAMPLE_PAYLOAD, "75056")

    subcategories = sorted(item.subcategory for item in amenities)
    assert subcategories == ["bus", "park", "pharmacy"]
    # bench (unmapped) and the coordinate-less pharmacy are rejected.
    assert rejected == 2
    assert all(item.commune_code == "75056" for item in amenities)
    pharmacy = next(item for item in amenities if item.subcategory == "pharmacy")
    assert pharmacy.source_id == "node/1"
    assert pharmacy.city == "Paris"


def test_overpass_query_filters_by_official_insee_area() -> None:
    query = build_overpass_query("75056", 120)
    assert '["ref:INSEE"="75056"]' in query
    assert "out center tags meta;" in query


def test_upsert_transforms_to_lambert93_and_is_idempotent() -> None:
    amenity = parse_elements(SAMPLE_PAYLOAD, "75056")[0][0]
    statement = build_amenity_upsert(amenity, date(2026, 9, 5))

    assert "INSERT INTO amenities" in statement
    assert "ST_Transform(ST_SetSRID(ST_MakePoint(" in statement
    assert ", 4326), 2154)" in statement
    assert "ON CONFLICT (source, source_id) DO UPDATE" in statement


def test_commune_codes_are_explicit_normalized_and_validated() -> None:
    assert configured_commune_codes(["75056", "75056", "69123"]) == ["69123", "75056"]

    with pytest.raises(ValueError, match="five alphanumeric"):
        configured_commune_codes(["75"])


def test_overpass_urls_prefers_configured_distinct_mirrors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "OSM_OVERPASS_URLS",
        "https://first.example/api, https://second.example/api, https://first.example/api",
    )

    assert overpass_urls() == ["https://first.example/api", "https://second.example/api"]


def test_oversized_optional_values_are_dropped_not_fatal() -> None:
    payload = {
        "elements": [
            {
                "type": "node",
                "id": 9,
                "lat": 48.85,
                "lon": 2.35,
                "tags": {
                    "amenity": "pharmacy",
                    "name": "Pharmacie",
                    "addr:postcode": "75001;75002",
                    "phone": "+33 1 00 00 00 00;+33 1 11 11 11 11;+33 1 22 22 22 22",
                },
            }
        ]
    }

    amenities, rejected = parse_elements(payload, "75056")

    assert rejected == 0
    assert amenities[0].name == "Pharmacie"
    assert amenities[0].postcode is None
    assert amenities[0].phone is None
