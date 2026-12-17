"""Assemble a planning draft from one myBK snapshot and one catalog version.

This boundary does not solve or persist a student's data. Missing sources stay
missing, and the existing draft contract decides which assumptions need review.
"""
from __future__ import annotations

from typing import Any

from .academic import normalize_mybk_academic_responses
from .group_matching import compare_groups
from .progress import normalize_progress
from .solver_input import build_solver_input
from .student_snapshot import prepare_student_snapshot


def prepare_planning_input_from_db(snapshot: dict[str, Any], scenario: dict[str, Any],
                                   version_id: str | None = None) -> dict[str, Any]:
    """Read the student's exact program from Pods and build an in-memory draft."""
    from .catalog_reader import read_catalog

    prepared = prepare_student_snapshot(snapshot)
    code = prepared["source_curriculum_code"]
    if not code:
        raise ValueError("Nguồn sinh viên thiếu mã chương trình")
    return prepare_planning_input(snapshot, read_catalog(code, version_id), scenario)


def prepare_planning_input(
    snapshot: dict[str, Any], catalog: dict[str, Any], scenario: dict[str, Any],
    public_curriculum: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Validate the snapshot and join its learning data to the exact catalog.

    A public curriculum may supply candidate group matches, never verified ones.
    The returned draft deliberately contains no personal identifiers or grades.
    """
    prepared = prepare_student_snapshot(snapshot)
    code = prepared["source_curriculum_code"]
    version = catalog.get("version") if isinstance(catalog, dict) else None
    if not code or not isinstance(version, dict) or version.get("source_code") != code:
        raise ValueError("Student curriculum does not match the catalog version")

    sources = snapshot["sources"]
    def response(name: str) -> dict[str, Any] | None:
        source = sources[name]
        return source.get("response") if source["status"] == "success" else None

    raw_progress = response("progress")
    progress = normalize_progress(raw_progress) if raw_progress is not None else None
    academic = normalize_mybk_academic_responses(response("grades"), response("schedule"), snapshot["semester"])
    comparison = compare_groups(catalog, public_curriculum) if public_curriculum is not None and progress is not None else None
    return build_solver_input(catalog, progress, code if progress is not None else None, academic,
                              scenario, comparison, snapshot["identity_field_check"])
