from decimal import Decimal
from pathlib import Path
import zipfile

import pytest

from data.ingestion.dvf.common import Dataset, aggregate_sql, normalize_rows, verify_archive, write_staging

FIXTURE = Path(__file__).parents[1] / "fixtures" / "dvf" / "dvf_plus_sample.csv"


def source_row(**overrides: str) -> dict[str, str]:
    row = {
        "idmutation": "12",
        "datemut": "2024-02-27",
        "coddep": "75",
        "l_codinsee": "75111",
        "libnatmut": "Vente",
        "valeurfonc": "229200.0",
        "sbati": "16.0",
        "sterr": "0.0",
        "codtypbien": "121",
        "libtypbien": "UN APPARTEMENT",
        "geompar_x": "654545.3022917021",
        "geompar_y": "6862993.279757222",
        "nbapt1pp": "1",
        "nbapt2pp": "0",
        "nbapt3pp": "0",
        "nbapt4pp": "0",
        "nbapt5pp": "0",
        "nbmai1pp": "0",
        "nbmai2pp": "0",
        "nbmai3pp": "0",
        "nbmai4pp": "0",
        "nbmai5pp": "0",
    }
    row.update(overrides)
    return row


def test_normalizes_one_transaction_per_mutation() -> None:
    transactions, duplicates = normalize_rows([source_row(), source_row()])

    assert duplicates == 1
    assert len(transactions) == 1
    assert transactions[0].property_type == "apartment"
    assert transactions[0].price_per_sqm == Decimal("14325")
    assert transactions[0].principal_rooms == 1


def test_preserves_land_and_other_sales_without_built_surface() -> None:
    transactions, _ = normalize_rows(
        [
            source_row(
                idmutation="1",
                libtypbien="UN TERRAIN",
                codtypbien="151",
                sbati="0.0",
                sterr="320.0",
            ),
            source_row(
                idmutation="2",
                libtypbien="UNE DEPENDANCE",
                codtypbien="131",
                sbati="0.0",
            ),
        ]
    )

    assert [transaction.property_type for transaction in transactions] == ["land", "other"]
    assert all(transaction.built_surface is None for transaction in transactions)
    assert all(transaction.price_per_sqm is None for transaction in transactions)


def test_preserves_sale_whose_price_per_sqm_rounds_to_zero() -> None:
    transactions, _ = normalize_rows([source_row(valeurfonc="1", sbati="209")])

    assert len(transactions) == 1
    assert transactions[0].price_per_sqm is None


def test_rejects_conflicting_rows_for_one_mutation() -> None:
    with pytest.raises(ValueError, match="Conflicting DVF\\+ rows"):
        normalize_rows([source_row(), source_row(valeurfonc="230000")])


def test_reads_verified_departmental_csv_archive(tmp_path: Path) -> None:
    archive_path = tmp_path / "dvf-plus.zip"
    staging_path = tmp_path / "staging.csv"
    with zipfile.ZipFile(archive_path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(FIXTURE, "1_DONNEES_LIVRAISON/dvf_plus_d75.csv")
    dataset = Dataset(
        name="test",
        source_url="https://example.test/dvf",
        archive_name=archive_path.name,
        reference_year=2024,
        geography_year=2024,
    )

    checksum = verify_archive(archive_path, dataset)
    metrics = write_staging(archive_path, staging_path)

    assert len(checksum) == 40
    assert metrics == (4, 3, 0, 0, 1)
    staging = staging_path.read_text(encoding="utf-8")
    assert "sample-1" in staging
    assert "sample-2" in staging
    assert "sample-3" in staging


def test_aggregate_sql_enforces_minimum_sample_and_known_geography() -> None:
    statement = aggregate_sql("iris", 5)

    assert "HAVING COUNT(*) >= 5" in statement
    assert "property_market_statistics_iris_unique_idx" not in statement
    with pytest.raises(ValueError, match="Unsupported aggregate geography"):
        aggregate_sql("location", 5)