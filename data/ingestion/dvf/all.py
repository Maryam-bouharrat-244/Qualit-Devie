from data.ingestion.dvf.common import Dataset, run_import

ILE_DE_FRANCE = Dataset(
    name="dvf-plus-ile-de-france",
    source_url="https://cerema.app.box.com/v/dvfplus-opendata/file/2192472020739",
    archive_name="DVF_PLUS_2026_1_CSV_R011_ED251.zip",
    reference_year=2025,
    geography_year=2026,
    expected_size=204_265_080,
    expected_sha1="9826860eafc2e156bdbbd6e52b8aeb8ac4a20a0e",
)


def main() -> None:
    run_import(ILE_DE_FRANCE)


if __name__ == "__main__":
    main()