from data.ingestion.geography.common import ImportSpec, run_import
from data.ingestion.geography.regions import ADMIN_EXPRESS_RESOURCE

SPEC = ImportSpec(
    dataset="departments",
    target_table="departments",
    staging_table="staging_departments",
    reference_year=2026,
    resource_url=ADMIN_EXPRESS_RESOURCE,
    source_file_environment="DEPARTMENTS_SOURCE_FILE",
    layer_candidates=("departement", "department"),
    field_candidates={
        "code": ("code_insee", "insee_dep", "code_dep"),
        "name": ("nom_officiel", "nom", "nom_dep"),
        "region_code": ("code_insee_de_la_region", "insee_reg", "code_reg"),
    },
    code_field="code",
    name_field="name",
    parent_table="regions",
    parent_source_field="region_code",
    parent_target_field="code",
    parent_id_column="region_id",
    expected_md5="6c4af34271288239b66930f0b4a6a090",
)


if __name__ == "__main__":
    run_import(SPEC)