from data.ingestion.geography import communes, departments, iris, regions
from data.ingestion.geography.common import run_import


def main() -> None:
    for spec in (regions.SPEC, departments.SPEC, communes.SPEC, iris.SPEC):
        run_import(spec)


if __name__ == "__main__":
    main()