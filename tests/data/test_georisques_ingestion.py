import pytest
from unittest.mock import patch

from data.ingestion.georisques.common import (
    GeorisquesSchemaError,
    build_observation_upsert,
    configured_commune_codes,
    parse_response,
)


PARIS_RESPONSE = {
    "results": 1,
    "page": 1,
    "total_pages": 1,
    "data": [
        {
            "risques_detail": [
                {
                    "num_risque": "11",
                    "libelle_risque_long": "Inondation",
                    "zone_sismicite": None,
                },
                {
                    "num_risque": "24",
                    "libelle_risque_long": "Transport de marchandises dangereuses",
                    "zone_sismicite": None,
                },
            ],
            "code_insee": "75056",
            "libelle_commune": "PARIS",
        }
    ],
    "response_code": 200,
    "message": None,
    "next": None,
    "previous": None,
}


def test_parse_real_gaspar_contract_without_inventing_exposure_levels() -> None:
    observations = parse_response(PARIS_RESPONSE, "75056")

    assert [item.category for item in observations] == ["natural_risk", "technological_risk"]
    assert [item.source_record_id for item in observations] == ["75056:11", "75056:24"]
    assert all(item.seismic_zone is None for item in observations)


def test_parse_rejects_wrong_commune_and_unknown_risk_family() -> None:
    with pytest.raises(GeorisquesSchemaError, match="Expected commune"):
        parse_response(PARIS_RESPONSE, "69123")

    payload = {**PARIS_RESPONSE, "data": [{**PARIS_RESPONSE["data"][0], "risques_detail": [
        {"num_risque": "99", "libelle_risque_long": "Inconnu", "zone_sismicite": None}
    ]}]}
    with pytest.raises(GeorisquesSchemaError, match="Unsupported GASPAR risk family"):
        parse_response(payload, "75056")


def test_upsert_uses_official_commune_geometry_and_is_idempotent() -> None:
    observation = parse_response(PARIS_RESPONSE, "75056")[0]
    statement = build_observation_upsert(7, observation)

    assert "FROM communes AS commune" in statement
    assert "commune.insee_code = '75056'" in statement
    assert "commune.geometry" in statement
    assert "official_commune_declaration" in statement
    assert '"scope":"commune"' in statement
    assert "ON CONFLICT (source_id, source_record_id) DO UPDATE" in statement


def test_commune_selection_is_explicit_or_comes_from_saved_locations() -> None:
    assert configured_commune_codes(["75056", "75056", "69123"]) == ["69123", "75056"]

    with patch("data.ingestion.georisques.common.query", return_value="75056\n69123"):
        assert configured_commune_codes() == ["69123", "75056"]

    with patch("data.ingestion.georisques.common.query", return_value=""):
        with pytest.raises(ValueError, match="No commune selected"):
            configured_commune_codes()