from data.ingestion.geography.common import ImportSpec, build_upsert_sql, resolve_fields


def test_source_fields_are_resolved_case_insensitively() -> None:
    fields = resolve_fields(
        ["INSEE_COM", "NOM", "INSEE_DEP"],
        {
            "code": ("insee_com", "code_insee"),
            "name": ("nom",),
            "department_code": ("insee_dep",),
        },
    )

    assert fields == {
        "code": "INSEE_COM",
        "name": "NOM",
        "department_code": "INSEE_DEP",
    }


def test_import_sql_is_idempotent_and_repairs_geometry() -> None:
    spec = ImportSpec(
        dataset="communes",
        target_table="communes",
        staging_table="staging_communes",
        reference_year=2026,
        resource_url="https://example.test/resource",
        source_file_environment="COMMUNES_SOURCE_FILE",
        layer_candidates=("commune",),
        field_candidates={},
        code_field="code",
        name_field="name",
        parent_table="departments",
        parent_source_field="department_code",
        parent_target_field="code",
        parent_id_column="department_id",
    )

    statement = build_upsert_sql(
        spec,
        {"code": "INSEE_COM", "name": "NOM", "department_code": "INSEE_DEP"},
    )

    assert "ON CONFLICT" in statement
    assert "CASE WHEN ST_IsValid" in statement
    assert "ST_MakeValid" in statement
    assert "ST_Force2D" in statement
    assert "ANALYZE" in statement


def test_iris_parent_can_fall_back_to_spatial_resolution() -> None:
    spec = ImportSpec(
        dataset="iris",
        target_table="iris",
        staging_table="staging_iris",
        reference_year=2026,
        resource_url="https://example.test/resource",
        source_file_environment="IRIS_SOURCE_FILE",
        layer_candidates=("contours_iris",),
        field_candidates={},
        code_field="code",
        name_field="name",
        parent_table="communes",
        parent_source_field="commune_code",
        parent_target_field="insee_code",
        parent_id_column="commune_id",
        parent_spatial_fallback=True,
    )

    statement = build_upsert_sql(
        spec,
        {"code": "code_iris", "name": "nom_iris", "commune_code": "code_insee"},
    )

    assert "JOIN LATERAL" in statement
    assert "ST_PointOnSurface" in statement
    assert "ST_Covers" in statement