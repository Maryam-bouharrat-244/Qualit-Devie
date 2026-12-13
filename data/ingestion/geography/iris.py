from data.ingestion.geography.common import ImportSpec, run_import

IRIS_RESOURCE = "https://data.geopf.fr/telechargement/resource/CONTOURS-IRIS/CONTOURS-IRIS_3-0__GPKG_LAMB93_FXX_2026-01-01"

SPEC = ImportSpec(
    dataset="iris",
    target_table="iris",
    staging_table="staging_iris",
    reference_year=2026,
    resource_url=IRIS_RESOURCE,
    source_file_environment="IRIS_SOURCE_FILE",
    layer_candidates=("contours_iris", "iris", "iris_ge"),
    field_candidates={
        "code": ("code_iris", "dciris"),
        "name": ("nom_iris", "nom", "libiris"),
        "commune_code": ("code_insee", "insee_com", "depcom", "code_com"),
    },
    code_field="code",
    name_field="name",
    parent_table="communes",
    parent_source_field="commune_code",
    parent_target_field="insee_code",
    parent_id_column="commune_id",
    expected_md5="0462dcf1de71cca15c5de7466ad7602d",
    parent_spatial_fallback=True,
)


if __name__ == "__main__":
    run_import(SPEC)