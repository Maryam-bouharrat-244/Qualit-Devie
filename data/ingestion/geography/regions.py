from data.ingestion.geography.common import ImportSpec, run_import

ADMIN_EXPRESS_RESOURCE = "https://data.geopf.fr/telechargement/resource/ADMIN-EXPRESS/ADMIN-EXPRESS_4-0__GPKG_LAMB93_FXX_2026-08-25"

SPEC = ImportSpec(
    dataset="regions",
    target_table="regions",
    staging_table="staging_regions",
    reference_year=2026,
    resource_url=ADMIN_EXPRESS_RESOURCE,
    source_file_environment="REGIONS_SOURCE_FILE",
    layer_candidates=("region",),
    field_candidates={
        "code": ("code_insee", "insee_reg", "code_reg"),
        "name": ("nom_officiel", "nom", "nom_reg"),
    },
    code_field="code",
    name_field="name",
    expected_md5="6c4af34271288239b66930f0b4a6a090",
)


if __name__ == "__main__":
    run_import(SPEC)