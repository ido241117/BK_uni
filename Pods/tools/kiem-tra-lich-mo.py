"""Read-only quality report for the local historical offering snapshot.

Optional --html/--term compares a saved school table to the snapshot; equality
does not prove that the page was complete or that courses will be offered.
"""
from __future__ import annotations

import argparse
import collections
import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
from pods.offering_source_audit import audit_offering_snapshot, compare_schedule_observations


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--curriculum", help="Mã CTĐT Pods để thống kê thêm (đọc PostgreSQL local)")
    parser.add_argument("--html", type=Path, help="Trang môn mở lớp đã lưu")
    parser.add_argument("--term", help="Kỳ tương ứng trang đã lưu")
    parser.add_argument("--schedule-document", type=Path, help="Tài liệu local chứa mẫu JSON thời khóa biểu (chỉ in thống kê)")
    args = parser.parse_args()
    if (args.html or args.schedule_document) and not args.term:
        parser.error("Cần truyền --term khi đối chiếu HTML hoặc thời khóa biểu")
    if args.term and not (args.html or args.schedule_document):
        parser.error("--term cần đi cùng --html hoặc --schedule-document")
    source = root / "data" / "bkuni-hoc-vu"
    courses = json.loads((source / "courses.json").read_text(encoding="utf-8"))
    history = json.loads((source / "course_opened_semesters.json").read_text(encoding="utf-8"))
    counts = collections.Counter(row["semester_code"] for row in history)
    pairs = {(str(row["course_id"]), row["semester_code"]) for row in history}
    terms_to_courses: dict[str, set[str]] = collections.defaultdict(set)
    for course_id, term in pairs:
        terms_to_courses[term].add(course_id)
    ordered_terms = sorted(counts)
    result = {"scope": "historical_snapshot_not_completeness_proof", "rows": len(history),
              "distinct_pairs": len(pairs), "periods": [{"term": term, "count": counts[term]} for term in sorted(counts)],
              "adjacent_period_overlaps": [{"first": first, "second": second,
                                            "shared": len(terms_to_courses[first] & terms_to_courses[second]),
                                            "only_first": len(terms_to_courses[first] - terms_to_courses[second]),
                                            "only_second": len(terms_to_courses[second] - terms_to_courses[first])}
                                           for first, second in zip(ordered_terms, ordered_terms[1:])],
              "source_completeness_verified": False}
    if args.curriculum:
        from pods.catalog_reader import read_catalog
        catalog = read_catalog(args.curriculum)
        codes = {str(row["code"]).strip().upper() for row in catalog["courses"]}
        ids_by_code: dict[str, set[str]] = collections.defaultdict(set)
        for row in courses:
            if isinstance(row.get("code"), str) and row.get("id"):
                ids_by_code[row["code"].strip().upper()].add(str(row["id"]))
        single_ids = {next(iter(ids_by_code[code])) for code in codes if len(ids_by_code[code]) == 1}
        program_counts = collections.Counter(row["semester_code"] for row in history if str(row["course_id"]) in single_ids)
        result["curriculum"] = {"course_count": len(codes), "unique_matches": len(single_ids),
                                "ambiguous_or_missing_codes": sum(len(ids_by_code[c]) != 1 for c in codes),
                                "periods": [{"term": term, "count": program_counts[term]} for term in sorted(counts)]}
    if args.html:
        result["html_comparison"] = audit_offering_snapshot(args.html.read_text(encoding="utf-8"), args.term, courses, history)
    if args.schedule_document:
        document = args.schedule_document.read_text(encoding="utf-8")
        decoder = json.JSONDecoder()
        samples = []
        for index, char in enumerate(document):
            if char != "[":
                continue
            try:
                value, _ = decoder.raw_decode(document, index)
            except (ValueError, RecursionError):
                continue
            if isinstance(value, list) and len(value) > 3 and isinstance(value[0], dict) and "semesterYearCode" in value[0]:
                samples.append(value)
        if len(samples) != 1:
            raise ValueError("Không xác định được duy nhất mẫu thời khóa biểu")
        result["schedule_comparison"] = compare_schedule_observations(samples[0], args.term, courses, history)
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
