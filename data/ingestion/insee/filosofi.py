from data.ingestion.insee.common import Dataset, Indicator, run_import

DATASET = Dataset(
    name="filosofi",
    source_id="INSEE_FILOSOFI_2021",
    source_url="https://www.insee.fr/fr/statistiques/fichier/8229323/BASE_TD_FILO_IRIS_2021_DISP_CSV.zip",
    reference_year=2021,
    geography_year=2022,
    raw_subdirectory="filosofi/2021",
    archive_name="filosofi-disposable-2021.zip",
    csv_name="BASE_TD_FILO_IRIS_2021_DISP.csv",
    indicators=(
        Indicator("median_income_per_consumption_unit", "income", "Revenu médian", "Médiane du revenu disponible par unité de consommation", "€/UC", "DISP_MED21"),
        Indicator("income_q1", "income", "Premier quartile", "Premier quartile du revenu disponible par unité de consommation", "€/UC", "DISP_Q121"),
        Indicator("income_q3", "income", "Troisième quartile", "Troisième quartile du revenu disponible par unité de consommation", "€/UC", "DISP_Q321"),
        Indicator("income_d1", "income", "Premier décile", "Premier décile du revenu disponible par unité de consommation", "€/UC", "DISP_D121"),
        Indicator("income_d2", "income", "Deuxième décile", "Deuxième décile du revenu disponible par unité de consommation", "€/UC", "DISP_D221"),
        Indicator("income_d3", "income", "Troisième décile", "Troisième décile du revenu disponible par unité de consommation", "€/UC", "DISP_D321"),
        Indicator("income_d4", "income", "Quatrième décile", "Quatrième décile du revenu disponible par unité de consommation", "€/UC", "DISP_D421"),
        Indicator("income_d6", "income", "Sixième décile", "Sixième décile du revenu disponible par unité de consommation", "€/UC", "DISP_D621"),
        Indicator("income_d7", "income", "Septième décile", "Septième décile du revenu disponible par unité de consommation", "€/UC", "DISP_D721"),
        Indicator("income_d8", "income", "Huitième décile", "Huitième décile du revenu disponible par unité de consommation", "€/UC", "DISP_D821"),
        Indicator("income_d9", "income", "Neuvième décile", "Neuvième décile du revenu disponible par unité de consommation", "€/UC", "DISP_D921"),
        Indicator("poverty_rate", "income", "Taux de pauvreté", "Taux de pauvreté au seuil de 60 %", "%", "DISP_TP6021"),
        Indicator("income_inequality", "income", "Indice de Gini", "Indice de Gini du niveau de vie", "indice", "DISP_GI21"),
    ),
)


if __name__ == "__main__":
    run_import(DATASET)