import argparse

from data.ingestion.georisques.common import run_import


def main() -> None:
    parser = argparse.ArgumentParser(description="Import official GASPAR commune risks")
    parser.add_argument("--code-insee", action="append", dest="commune_codes")
    parser.add_argument("--refresh", action="store_true")
    parser.add_argument("--reference-year", type=int)
    arguments = parser.parse_args()
    run_import(arguments.commune_codes, arguments.refresh, arguments.reference_year)


if __name__ == "__main__":
    main()