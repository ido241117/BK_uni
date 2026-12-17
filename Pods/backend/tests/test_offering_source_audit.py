import json
import unittest

from pods.offering_source_audit import audit_offering_snapshot, compare_schedule_observations


def html(*rows):
    body = "".join(f'<tr id="monHoc{i}"><td>{i}</td><td></td><td>{code}</td><td>{name}</td><td>{credits}</td></tr>'
                   for i, (code, name, credits) in enumerate(rows, 1))
    return f'<html><table id="tblMonHocMoLop">{body}</table></html>'


class OfferingSourceAuditTest(unittest.TestCase):
    def setUp(self):
        self.courses = [{"id": "1", "code": "A"}, {"id": "2", "code": "B"}, {"id": "3", "code": "C"}]
        self.records = [{"course_id": "1", "semester_code": "261"},
                        {"course_id": "2", "semester_code": "261"},
                        {"course_id": "3", "semester_code": "252"}]

    def test_identical_table_is_only_an_artifact_comparison(self):
        out = audit_offering_snapshot(html(("a", "Môn A", "3"), ("B", "Môn B", "0")), "20261", self.courses, self.records)
        self.assertEqual(out["matching_count"], 2)
        self.assertEqual(out["html_only"], [])
        self.assertEqual(out["snapshot_only"], [])
        self.assertFalse(out["source_completeness_verified"])

    def test_differences_are_preserved_in_both_directions(self):
        out = audit_offering_snapshot(html(("A", "Môn A", "3"), ("C", "Môn C", "2")), "261", self.courses, self.records)
        self.assertEqual(out["html_only"], ["C"])
        self.assertEqual(out["snapshot_only"], ["B"])

    def test_missing_invalid_or_duplicate_rows_are_rejected(self):
        for value in ("<html></html>", html(("A", "Môn A", "1.5")), html(("A", "A", "1"), ("a", "A", "1"))):
            with self.subTest(value=value), self.assertRaises(ValueError):
                audit_offering_snapshot(value, "261", self.courses, self.records)

    def test_malformed_or_ambiguous_catalog_is_rejected(self):
        for courses in (self.courses + [{"id": "4", "code": "a"}], self.courses + [{"id": "1", "code": "Z"}]):
            with self.assertRaises(ValueError):
                audit_offering_snapshot(html(("A", "A", "3")), "261", courses, self.records)

    def test_schedule_comparison_only_returns_counts_and_deduplicates(self):
        schedule = [{"semesterYearCode": "20261", "mssv": "PRIVATE", "subject": {"code": "A"}},
                    {"semesterYearCode": "20261", "mssv": "PRIVATE", "subject": {"code": "A"}},
                    {"semesterYearCode": "20261", "subject": {"code": "C"}},
                    {"semesterYearCode": "20261", "subject": {"code": "X"}},
                    {"semesterYearCode": "20252", "subject": {"code": "B"}},
                    {"semesterYearCode": "20261", "subject": None}]
        out = compare_schedule_observations(schedule, "261", self.courses, self.records)
        self.assertEqual(out["distinct_schedule_codes"], 3)
        self.assertEqual(out["counts"], {"recorded": 1, "not_recorded": 1, "not_in_catalog": 1, "ambiguous_code": 0})
        self.assertEqual(out["ignored_schedule_rows"], 2)
        self.assertNotIn("PRIVATE", json.dumps(out))
        self.assertFalse(out["source_completeness_verified"])

    def test_duplicate_code_is_ambiguous_not_assumed_open(self):
        courses = self.courses + [{"id": "4", "code": "a"}]
        schedule = [{"semesterYearCode": "20261", "subject": {"code": "A"}}]
        out = compare_schedule_observations(schedule, "261", courses, self.records)
        self.assertEqual(out["counts"]["ambiguous_code"], 1)
