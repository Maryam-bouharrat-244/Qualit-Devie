from data.ingestion.geography.common import ImportSpec, run_import
from data.ingestion.geography.regions import ADMIN_EXPRESS_RESOURCE

SPEC = ImportSpec(
    dataset="communes",
    target_table="communes",
    staging_table="staging_communes",
    reference_year=2026,
    resource_url=ADMIN_EXPRESS_RESOURCE,
    source_file_environment="COMMUNES_SOURCE_FILE",
    layer_candidates=("commune",),
    field_candidates={
        "code": ("code_insee", "insee_com", "code_com"),
        "name": ("nom_officiel", "nom", "nom_com"),
        "department_code": ("code_insee_du_departement", "insee_dep", "code_dep"),
    },
    code_field="code",
    name_field="name",
    parent_table="departments",
    parent_source_field="department_code",
    parent_target_field="code",
    parent_id_column="department_id",
    expected_md5="6c4af34271288239b66930f0b4a6a090",
)


if __name__ == "__main__":
    run_import(SPEC)