import argparse

from data.ingestion.amenities.osm.common import run_import


def main() -> None:
    parser = argparse.ArgumentParser(description="Import OpenStreetMap amenities via Overpass")
    parser.add_argument("--code-insee", action="append", dest="commune_codes")
    parser.add_argument("--refresh", action="store_true")
    arguments = parser.parse_args()
    run_import(arguments.commune_codes, arguments.refresh)


if __name__ == "__main__":
    main()
