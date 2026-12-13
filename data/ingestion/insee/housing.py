from data.ingestion.insee.common import Dataset, Indicator, ratio, run_import, sum_ratio

DATASET = Dataset(
    name="housing",
    source_id="INSEE_RP_LOG_2022",
    source_url="https://www.insee.fr/fr/statistiques/fichier/8647012/base-ic-logement-2022_csv.zip",
    reference_year=2022,
    geography_year=2024,
    raw_subdirectory="housing/2022",
    archive_name="housing-2022.zip",
    csv_name="base-ic-logement-2022.CSV",
    indicators=(
        Indicator("housing_total", "housing", "Logements", "Nombre total de logements", "logements", "P22_LOG"),
        Indicator("main_residences", "housing", "Résidences principales", "Nombre de résidences principales", "logements", "P22_RP"),
        Indicator("secondary_residences", "housing", "Résidences secondaires", "Résidences secondaires et logements occasionnels", "logements", "P22_RSECOCC"),
        Indicator("vacant_housing", "housing", "Logements vacants", "Nombre de logements vacants", "logements", "P22_LOGVAC"),
        Indicator("main_residence_share", "housing", "Part des résidences principales", "Résidences principales parmi les logements", "%", None, ratio("P22_RP", "P22_LOG"), "1", "P22_RP / P22_LOG * 100"),
        Indicator("vacancy_rate", "housing", "Taux de vacance", "Logements vacants parmi les logements", "%", None, ratio("P22_LOGVAC", "P22_LOG"), "1", "P22_LOGVAC / P22_LOG * 100"),
        Indicator("houses_share", "housing", "Part des maisons", "Maisons parmi les logements", "%", None, ratio("P22_MAISON", "P22_LOG"), "1", "P22_MAISON / P22_LOG * 100"),
        Indicator("apartments_share", "housing", "Part des appartements", "Appartements parmi les logements", "%", None, ratio("P22_APPART", "P22_LOG"), "1", "P22_APPART / P22_LOG * 100"),
        Indicator("average_rooms", "housing", "Nombre moyen de pièces", "Nombre moyen de pièces par résidence principale", "pièces", None, ratio("P22_NBPI_RP", "P22_RP", 1), "1", "P22_NBPI_RP / P22_RP"),
        Indicator("owner_occupied_share", "housing", "Part des propriétaires", "Résidences principales occupées par leur propriétaire", "%", None, ratio("P22_RP_PROP", "P22_RP"), "1", "P22_RP_PROP / P22_RP * 100"),
        Indicator("tenant_share", "housing", "Part des locataires", "Résidences principales occupées par des locataires", "%", None, ratio("P22_RP_LOC", "P22_RP"), "1", "P22_RP_LOC / P22_RP * 100"),
        Indicator("housing_before_1945_share", "housing", "Logements avant 1946", "Résidences principales construites avant 1946", "%", None, sum_ratio(("P22_RP_ACH1919", "P22_RP_ACH1945"), "P22_RP_ACHTOT"), "1", "(P22_RP_ACH1919 + P22_RP_ACH1945) / P22_RP_ACHTOT * 100"),
        Indicator("housing_1945_1970_share", "housing", "Logements 1946-1970", "Résidences principales construites de 1946 à 1970", "%", None, ratio("P22_RP_ACH1970", "P22_RP_ACHTOT"), "1", "P22_RP_ACH1970 / P22_RP_ACHTOT * 100"),
        Indicator("housing_1971_1990_share", "housing", "Logements 1971-1990", "Résidences principales construites de 1971 à 1990", "%", None, ratio("P22_RP_ACH1990", "P22_RP_ACHTOT"), "1", "P22_RP_ACH1990 / P22_RP_ACHTOT * 100"),
        Indicator("housing_1991_2005_share", "housing", "Logements 1991-2005", "Résidences principales construites de 1991 à 2005", "%", None, ratio("P22_RP_ACH2005", "P22_RP_ACHTOT"), "1", "P22_RP_ACH2005 / P22_RP_ACHTOT * 100"),
        Indicator("housing_after_2005_share", "housing", "Logements après 2005", "Résidences principales construites de 2006 à 2019", "%", None, ratio("P22_RP_ACH2019", "P22_RP_ACHTOT"), "1", "P22_RP_ACH2019 / P22_RP_ACHTOT * 100"),
        Indicator("car_ownership_share", "housing", "Ménages motorisés", "Résidences principales disposant d'au moins une voiture", "%", None, ratio("P22_RP_VOIT1P", "P22_RP"), "1", "P22_RP_VOIT1P / P22_RP * 100"),
    ),
)


if __name__ == "__main__":
    run_import(DATASET)