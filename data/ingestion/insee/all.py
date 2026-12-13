from data.ingestion.insee import filosofi, households, housing, population
from data.ingestion.insee.common import run_import


def main() -> None:
    for dataset in (population.DATASET, households.DATASET, housing.DATASET, filosofi.DATASET):
        run_import(dataset)


if __name__ == "__main__":
    main()