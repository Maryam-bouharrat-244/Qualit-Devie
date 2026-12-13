from data.ingestion.insee.common import Dataset, Indicator, ratio, run_import, sum_ratio

DATASET = Dataset(
    name="households",
    source_id="INSEE_RP_FAM_2022",
    source_url="https://www.insee.fr/fr/statistiques/fichier/8647008/base-ic-couples-familles-menages-2022_csv.zip",
    reference_year=2022,
    geography_year=2024,
    raw_subdirectory="households/2022",
    archive_name="households-2022.zip",
    csv_name="base-ic-couples-familles-menages-2022.CSV",
    indicators=(
        Indicator("households_total", "households", "Ménages", "Nombre de ménages", "ménages", "C22_MEN"),
        Indicator("average_household_size", "households", "Taille moyenne", "Nombre moyen de personnes par ménage", "personnes", None, ratio("C22_PMEN", "C22_MEN", 1), "1", "C22_PMEN / C22_MEN"),
        Indicator("single_person_households_share", "households", "Ménages d'une personne", "Part des ménages composés d'une personne", "%", None, ratio("C22_MENPSEUL", "C22_MEN"), "1", "C22_MENPSEUL / C22_MEN * 100"),
        Indicator("families_share", "households", "Ménages avec famille", "Part des ménages comprenant au moins une famille", "%", None, ratio("C22_MENFAM", "C22_MEN"), "1", "C22_MENFAM / C22_MEN * 100"),
        Indicator("families_with_children_share", "households", "Familles avec enfants", "Part des familles avec enfants", "%", None, sum_ratio(("C22_COUPAENF", "C22_FAMMONO"), "C22_FAM"), "1", "(C22_COUPAENF + C22_FAMMONO) / C22_FAM * 100"),
        Indicator("single_parent_families_share", "households", "Familles monoparentales", "Part des familles monoparentales", "%", None, ratio("C22_FAMMONO", "C22_FAM"), "1", "C22_FAMMONO / C22_FAM * 100"),
        Indicator("couples_with_children_share", "households", "Couples avec enfants", "Part des familles formées d'un couple avec enfants", "%", None, ratio("C22_COUPAENF", "C22_FAM"), "1", "C22_COUPAENF / C22_FAM * 100"),
        Indicator("couples_without_children_share", "households", "Couples sans enfant", "Part des familles formées d'un couple sans enfant", "%", None, ratio("C22_COUPSENF", "C22_FAM"), "1", "C22_COUPSENF / C22_FAM * 100"),
    ),
)


if __name__ == "__main__":
    run_import(DATASET)