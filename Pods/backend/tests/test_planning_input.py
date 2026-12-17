import json
import unittest
from unittest.mock import patch

from pods.planning_input import prepare_planning_input, prepare_planning_input_from_db
from test_student_snapshot import sample
from test_solver_input import catalog


class PlanningInputTest(unittest.TestCase):
    def test_combines_sources_without_personal_details_or_silent_solver_claim(self):
        cat = catalog()
        cat["version"]["source_code"] = "C"
        data = sample()
        data["token"] = "PRIVATE_TOKEN"
        draft = prepare_planning_input(data, cat, {"terms": []})
        self.assertFalse(draft["ready_to_solve"])
        self.assertEqual(len(draft["student"]["groups"]), 2)
        self.assertEqual(draft["student"]["academic_source_availability"], {"grades": True, "schedule": True})
        self.assertEqual(draft["student"]["academic_courses"][0]["course_code"], "A")
        encoded = json.dumps(draft)
        for secret in ("PRIVATE_TOKEN", "PRIVATE_STUDENT", "PRIVATE_NAME"):
            self.assertNotIn(secret, encoded)
        self.assertNotIn('"diemSo"', encoded)

    def test_missing_schedule_is_not_a_successful_empty_schedule(self):
        cat = catalog()
        cat["version"]["source_code"] = "C"
        data = sample()
        data["sources"]["schedule"] = {"status": "failed", "response": None}
        data["identity_field_check"]["schedule"]["status"] = "not_provided"
        draft = prepare_planning_input(data, cat, {"terms": []})
        self.assertFalse(draft["student"]["academic_source_availability"]["schedule"])
        self.assertIn("schedule_missing", [issue["code"] for issue in draft["issues"]])

    def test_wrong_curriculum_is_rejected(self):
        with self.assertRaises(ValueError):
            prepare_planning_input(sample(), catalog(), {"terms": []})

    def test_database_adapter_uses_the_students_curriculum_and_explicit_version(self):
        cat = catalog()
        cat["version"]["source_code"] = "C"
        with patch("pods.catalog_reader.read_catalog", return_value=cat) as reader:
            draft = prepare_planning_input_from_db(sample(), {"terms": []}, "version")
        reader.assert_called_once_with("C", "version")
        self.assertFalse(draft["ready_to_solve"])

    def test_database_cannot_silently_return_other_curriculum(self):
        with patch("pods.catalog_reader.read_catalog", return_value=catalog()):
            with self.assertRaises(ValueError):
                prepare_planning_input_from_db(sample(), {"terms": []})


if __name__ == "__main__":
    unittest.main()
