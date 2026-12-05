"""Read one exact local Pods curriculum version for a planning draft."""
from __future__ import annotations

from typing import Any

import psycopg
from psycopg.rows import dict_row

from .settings import db_connect

def read_public_curriculum(code: str) -> dict[str, Any]:
    """Read the exact public source used for group comparison, without guessing a cohort."""
    if not isinstance(code, str) or not code.strip():
        raise ValueError("Thiếu mã chương trình")
    with db_connect() as conn:
        conn.execute("SET TRANSACTION READ ONLY")
        rows = conn.execute("""SELECT d.payload FROM pods_source.curriculum_catalog c
            JOIN pods_source.curriculum_detail d ON d.source_id = c.source_id
            WHERE c.source_code = %s""", (code.strip(),)).fetchall()
    if len(rows) != 1 or not isinstance(rows[0][0], dict) or rows[0][0].get("code") != code.strip():
        raise ValueError("Không tìm được đúng một nguồn chương trình")
    return rows[0][0]


def read_catalog(code: str, version_id: str | None = None) -> dict[str, Any]:
    """Read consistently in one read-only transaction; never choose between versions."""
    if not isinstance(code, str) or not code.strip():
        raise ValueError("Thiếu mã chương trình")
    with db_connect(row_factory=dict_row) as conn:
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        versions = conn.execute("""SELECT v.id::text, v.source_batch_id, v.source_version,
            v.verification_status, c.source_code FROM pods_catalog.curriculum c
            JOIN pods_catalog.curriculum_version v ON v.curriculum_id=c.id
            WHERE c.source_code=%s AND (%s::uuid IS NULL OR v.id=%s::uuid)""",
                                (code.strip(), version_id, version_id)).fetchall()
        if len(versions) != 1:
            raise ValueError("Không tìm được đúng một phiên bản chương trình")
        version = versions[0]
        queries = {
            "courses": """SELECT c.code,cc.name,cc.credits::text,cc.recommended_year,cc.recommended_term
                FROM pods_catalog.curriculum_course cc JOIN pods_catalog.course c ON c.id=cc.course_id
                WHERE cc.version_id=%s ORDER BY c.code""",
            "groups": """SELECT id::text,parent_id::text,specialization_id::text,name,source_kind,source_pool_scope,
                required_count::text,required_credits::text,source_payload->>'pool_course_credits' AS source_pool_course_credits,
                source_payload->>'recommended_year' AS source_recommended_year,
                source_payload->>'recommended_term' AS source_recommended_term
                FROM pods_catalog.requirement_group WHERE version_id=%s ORDER BY id""",
            "group_courses": """SELECT g.group_id::text,c.code FROM pods_catalog.group_course g
                JOIN pods_catalog.course c ON c.id=g.course_id WHERE g.version_id=%s ORDER BY g.group_id,c.code""",
            "relations": """SELECT a.code course,b.code related_course,r.source_relation_type,r.verification_status
                FROM pods_catalog.course_relation r JOIN pods_catalog.course a ON a.id=r.course_id
                JOIN pods_catalog.course b ON b.id=r.related_course_id WHERE r.version_id=%s
                ORDER BY a.code,b.code,r.source_relation_type""",
            "specializations": "SELECT id::text,code,name FROM pods_catalog.specialization WHERE version_id=%s ORDER BY id",
            "requirements": "SELECT name,detail FROM pods_catalog.requirement WHERE version_id=%s ORDER BY name",
            "categories": "SELECT id::text,name FROM pods_catalog.category WHERE version_id=%s ORDER BY id",
            "category_courses": """SELECT g.category_id::text,c.code FROM pods_catalog.category_course g
                JOIN pods_catalog.course c ON c.id=g.course_id WHERE g.version_id=%s ORDER BY g.category_id,c.code""",
        }
        data = {"version": version}
        for name, query in queries.items():
            data[name] = conn.execute(query, (version["id"],)).fetchall()
        return data
