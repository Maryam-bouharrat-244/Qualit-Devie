import csv
import json
from pathlib import Path

import pytest

from data.ingestion.insee import common
from data.ingestion.insee.common import Dataset, Indicator, density, parse_numeric, ratio

FIXTURES = Path("/tests/fixtures/insee")


def test_read_csv_and_map_iris_code(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(common, "known_iris_areas", lambda: {"TESTIRIS1": 2.0})
    dataset = Dataset(
        name="test-population",
        source_id="TEST_INSEE",
        source_url="https://example.test/test.csv",
        reference_year=2022,
        geography_year=2024,
        raw_subdirectory="test",
        archive_name="test.zip",
        csv_name="test.csv",
        indicators=(
            Indicator("population_total", "population", "Population", "Test", "personnes", "P22_POP"),
            Indicator("population_density", "population", "Densité", "Test", "personnes/km²", None, density("P22_POP"), "1", "P22_POP / area"),
        ),
    )
    output = tmp_path / "values.csv"

    rows_read, rows_matched, unmatched, values_written, null_values = common.write_long_values(
        dataset, FIXTURES / "population-test.csv", output
    )

    assert rows_read == 2
    assert rows_matched == 1
    assert unmatched == ["UNKNOWN01"]
    assert values_written == 2
    assert null_values == 0
    with output.open(encoding="utf-8") as file:
        values = list(csv.DictReader(file, delimiter=";"))
    assert float(values[0]["value_numeric"]) == 1000
    assert float(values[1]["value_numeric"]) == 500


def test_confidential_and_unavailable_values_remain_null() -> None:
    confidential, confidential_metadata = parse_numeric("s")
    unavailable, unavailable_metadata = parse_numeric("nd")

    assert confidential is None
    assert confidential_metadata == {"availability": "confidential", "source_marker": "s"}
    assert unavailable is None
    assert unavailable_metadata["availability"] == "not_available"


def test_filosofi_csv_confidentiality_is_preserved(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(
        common,
        "known_iris_areas",
        lambda: {"TESTIRIS1": 1.0, "TESTIRIS2": 1.0},
    )
    dataset = Dataset(
        name="test-filosofi",
        source_id="TEST_FILOSOFI",
        source_url="https://example.test/test.csv",
        reference_year=2021,
        geography_year=2022,
        raw_subdirectory="test",
        archive_name="test.zip",
        csv_name="test.csv",
        indicators=(
            Indicator("median_income", "income", "Médiane", "Test", "€", "DISP_MED21"),
            Indicator("poverty_rate", "income", "Pauvreté", "Test", "%", "DISP_TP6021"),
        ),
    )
    output = tmp_path / "values.csv"

    _, _, _, _, null_values = common.write_long_values(
        dataset, FIXTURES / "filosofi-test.csv", output
    )

    assert null_values == 2
    with output.open(encoding="utf-8") as file:
        rows = list(csv.DictReader(file, delimiter=";"))
    confidential = next(row for row in rows if row["iris_code"] == "TESTIRIS2" and row["indicator_code"] == "median_income")
    assert confidential["value_numeric"] == ""
    assert json.loads(confidential["metadata"])["availability"] == "confidential"


def test_density_and_vacancy_rate_handle_zero_and_null() -> None:
    calculate_density = density("population")
    calculate_vacancy = ratio("vacant", "housing")

    assert calculate_density({"population": 900}, 3) == 300
    assert calculate_density({"population": 900}, 0) is None
    assert calculate_vacancy({"vacant": 20, "housing": 200}, None) == 10
    assert calculate_vacancy({"vacant": 20, "housing": 0}, None) is None