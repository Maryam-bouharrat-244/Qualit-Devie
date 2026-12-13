from data.ingestion.insee.common import Dataset, Indicator, density, run_import

DATASET = Dataset(
    name="population",
    source_id="INSEE_RP_POP_2022",
    source_url="https://www.insee.fr/fr/statistiques/fichier/8647014/base-ic-evol-struct-pop-2022_csv.zip",
    reference_year=2022,
    geography_year=2024,
    raw_subdirectory="population/2022",
    archive_name="population-2022.zip",
    csv_name="base-ic-evol-struct-pop-2022.CSV",
    indicators=(
        Indicator("population_total", "population", "Population", "Population totale", "personnes", "P22_POP"),
        Indicator("population_male", "population", "Hommes", "Population masculine", "personnes", "P22_POPH"),
        Indicator("population_female", "population", "Femmes", "Population féminine", "personnes", "P22_POPF"),
        Indicator("population_0_14", "population", "0 à 14 ans", "Population âgée de 0 à 14 ans", "personnes", "P22_POP0014"),
        Indicator("population_15_29", "population", "15 à 29 ans", "Population âgée de 15 à 29 ans", "personnes", "P22_POP1529"),
        Indicator("population_30_44", "population", "30 à 44 ans", "Population âgée de 30 à 44 ans", "personnes", "P22_POP3044"),
        Indicator("population_45_59", "population", "45 à 59 ans", "Population âgée de 45 à 59 ans", "personnes", "P22_POP4559"),
        Indicator("population_60_74", "population", "60 à 74 ans", "Population âgée de 60 à 74 ans", "personnes", "P22_POP6074"),
        Indicator("population_75_plus", "population", "75 ans ou plus", "Population âgée de 75 ans ou plus", "personnes", "P22_POP75P"),
        Indicator(
            "population_density", "population", "Densité", "Population par kilomètre carré de géométrie IRIS",
            "personnes/km²", None, density("P22_POP"), "1", "P22_POP / (ST_Area(iris.geometry) / 1000000)",
        ),
    ),
)


if __name__ == "__main__":
    run_import(DATASET)