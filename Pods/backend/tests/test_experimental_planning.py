import copy
import unittest

from pods.experimental_planning import solve_selected_subset
from pods.planning_input import prepare_planning_input
from test_student_snapshot import sample
from test_solver_input import catalog


def fixture(assumption="pass"):
    snapshot = sample()
    # The two attempts for A are failed/unknown, never a recorded pass.
    snapshot["sources"]["grades"]["response"]["data"][0]["diemDat"] = "0"
    cat = catalog()
    cat["version"]["source_code"] = "C"
    cat["courses"] = [{"code": c, "credits": 3} for c in ("A", "B", "C")]
    scenario = {"terms": [{"code": "T1", "kind": "main"}, {"code": "SUM", "kind": "summer"},
                          {"code": "T2", "kind": "main"}],
                "current_course_assumptions": {"A": assumption}}
    return prepare_planning_input(snapshot, cat, scenario)


class ExperimentalPlanningTest(unittest.TestCase):
    def test_current_pass_satisfies_prerequisite_in_scoped_experiment(self):
        draft = fixture("pass")
        out = solve_selected_subset(draft, [{"code": "B", "mandatory": True}], [], 0,
                                    {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertEqual(out["assumed_current_passes"], ["A"])
        self.assertEqual(out["unverified_relation_count"], 1)
        self.assertTrue(out["result"]["schedule_accepted"])
        self.assertNotIn("A", [c for term in out["result"]["result"]["terms"] for c in term["courses"]])

    def test_progress_pass_can_supply_missing_pass_from_grade_history(self):
        data = fixture("fail")
        data["student"]["groups"].append({"source_group_id": "extra", "rows": [
            {"kind": "source_row", "course_code": "A", "source_pass_flag": "1"}]})
        out = solve_selected_subset(data, [{"code": "B", "mandatory": True}], [], 0,
                                    {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertTrue(out["result"]["schedule_accepted"])
        self.assertEqual(out["relation_outcomes"][0]["basis"], "progress_reported_pass")
        self.assertEqual(out["assumed_current_passes"], [])
        self.assertTrue(any(note["course_code"] == "A" and note["progress_pass_without_grade_pass"] for note in out["pass_evidence_notes"]))

    def test_conflicting_progress_flags_cannot_supply_pass(self):
        data = fixture("fail")
        data["student"]["groups"].append({"source_group_id": "extra", "rows": [
            {"kind": "source_row", "course_code": "A", "source_pass_flag": "1"},
            {"kind": "source_row", "course_code": "A", "source_pass_flag": "0"}]})
        with self.assertRaises(ValueError):
            solve_selected_subset(data, [{"code": "B", "mandatory": True}], [], 0,
                                  {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)

    def test_current_failure_requires_scheduling_prerequisite(self):
        draft = fixture("fail")
        with self.assertRaises(ValueError):
            solve_selected_subset(draft, [{"code": "B", "mandatory": True}], [], 0,
                                  {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        out = solve_selected_subset(draft, [{"code": "A", "mandatory": True}, {"code": "B", "mandatory": True}],
                                    [], 0, {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertEqual(out["assumed_current_passes"], [])
        self.assertTrue(out["result"]["schedule_accepted"])
        positions = {c: i for i, term in enumerate(out["result"]["result"]["terms"]) for c in term["courses"]}
        self.assertLess(positions["A"], positions["B"])

    def test_expansion_adds_missing_prerequisite_before_solving(self):
        out = solve_selected_subset(fixture("fail"), [{"code": "B", "mandatory": True}], [], 0,
                                    {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True,
                                    expand_known_dependencies=True)
        self.assertTrue(out["result"]["schedule_accepted"])
        self.assertEqual(out["added_dependencies"][0]["related_course"], "A")
        positions = {c: i for i, term in enumerate(out["result"]["result"]["terms"]) for c in term["courses"]}
        self.assertLess(positions["A"], positions["B"])
        self.assertIn("relation_source_completeness_not_verified", out["limitations"])
        self.assertEqual(out["relation_outcomes"][0]["basis"], "future_pass_assumed")
        self.assertIn("future_prerequisite_and_corequisite_pass_assumed", out["limitations"])

    def test_failed_corequisite_cannot_count_as_passed(self):
        data = fixture("fail")
        data["catalog"]["relations"][0]["source_relation_type"] = "corequisite"
        with self.assertRaises(ValueError):
            solve_selected_subset(data, [{"code": "B", "mandatory": True}], [], 0,
                                  {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        out = solve_selected_subset(data, [{"code": "B", "mandatory": True}], [], 0,
                                    {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True,
                                    expand_known_dependencies=True)
        self.assertTrue(out["result"]["schedule_accepted"])
        edge = out["relation_outcomes"][0]
        self.assertEqual(edge["basis"], "future_pass_assumed")
        order = {term["code"]: i for i, term in enumerate(out["result"]["result"]["terms"])}
        self.assertLessEqual(order[edge["related_term"]], order[edge["course_term"]])

    def test_corequisite_recorded_pass_and_current_assumed_pass_are_distinct(self):
        data = fixture("pass")
        data["catalog"]["relations"][0]["source_relation_type"] = "corequisite"
        out = solve_selected_subset(data, [{"code": "B", "mandatory": True}], [], 0,
                                    {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertEqual(out["relation_outcomes"][0]["basis"], "assumed_current_pass")
        next(a for a in data["student"]["academic_courses"] if a["course_code"] == "A")["attempts"][0]["result"] = "passed"
        out = solve_selected_subset(data, [{"code": "B", "mandatory": True}], [], 0,
                                    {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertEqual(out["relation_outcomes"][0]["basis"], "recorded_pass")

    def test_recorded_pass_is_preserved_during_improvement_even_if_assumed_fail(self):
        draft = fixture("fail")
        next(a for a in draft["student"]["academic_courses"] if a["course_code"] == "A")["attempts"][0]["result"] = "passed"
        out = solve_selected_subset(draft, [{"code": "B", "mandatory": True}], [], 0,
                                    {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertEqual(out["assumed_current_passes"], [])
        self.assertTrue(out["result"]["schedule_accepted"])

    def test_fails_closed_for_missing_sources_and_unspecified_current_enrollment(self):
        draft = fixture()
        with self.assertRaises(ValueError):
            solve_selected_subset(draft, [{"code": "B", "mandatory": True}], [], 0, {"T1": 6, "T2": 6})
        draft["student"]["academic_source_availability"]["grades"] = False
        with self.assertRaises(ValueError):
            solve_selected_subset(draft, [{"code": "B", "mandatory": True}], [], 0, {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)

    def test_mismatched_student_sources_cannot_be_combined(self):
        data = fixture()
        data["student"]["source_identity_field_status"]["grades"] = "mismatch"
        with self.assertRaises(ValueError):
            solve_selected_subset(data, [{"code": "B", "mandatory": True}], [], 0,
                                  {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)

    def test_unknown_relation_is_never_silently_dropped(self):
        draft = fixture()
        draft["catalog"]["relations"][0]["source_relation_type"] = "unknown"
        with self.assertRaises(ValueError):
            solve_selected_subset(draft, [{"code": "B", "mandatory": True}], [], 0, {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)

    def test_recommendations_are_reported_but_not_treated_as_prerequisites(self):
        draft = fixture()
        draft["catalog"]["relations"].append({"course": "B", "related_course": "C",
                                               "source_relation_type": "recommended", "verification_status": "unverified"})
        out = solve_selected_subset(draft, [{"code": "B", "mandatory": True}], [], 0,
                                    {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertTrue(out["result"]["schedule_accepted"])
        self.assertEqual(out["advisory_relation_count"], 1)
        self.assertIn("recommended_relations_not_applied", out["limitations"])

    def test_draft_remains_unchanged(self):
        draft = fixture()
        before = copy.deepcopy(draft)
        solve_selected_subset(draft, [{"code": "B", "mandatory": True}], [], 0, {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertEqual(draft, before)

    def test_special_conditions_remain_visible_after_experimental_solve(self):
        data = fixture()
        data["student"]["special_conditions"] = [{"name": "Language", "source_status": "not_reported_pass"}]
        out = solve_selected_subset(data, [{"code": "B", "mandatory": True}], [], 0,
                                    {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertTrue(out["result"]["schedule_accepted"])
        self.assertEqual(out["special_conditions"][0]["source_status"], "not_reported_pass")
        self.assertIn("special_conditions_not_all_reported_passed", out["limitations"])

    def test_target_and_preferences_report_modeled_work_not_graduation(self):
        draft = fixture()
        draft["scenario"]["graduation_term"] = "T2"
        draft["scenario"]["terms"][0]["credit_preference"] = {"desired": "6"}
        out = solve_selected_subset(draft, [{"code": "B", "mandatory": True}], [], 0,
                                    {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertEqual(out["target_report"]["status"], "on_or_before_target")
        self.assertIn("target_applies_to_modeled_work_only_not_graduation", out["limitations"])
        self.assertEqual(out["result"]["result"]["preference_results"][0]["desired_difference_thousandths"], -3000)

    def test_target_is_reported_late_when_prerequisite_needs_an_earlier_term(self):
        data = fixture("fail")
        data["scenario"]["graduation_term"] = "T1"
        out = solve_selected_subset(data, [{"code": "A", "mandatory": True}, {"code": "B", "mandatory": True}],
                                    [], 0, {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertEqual(out["target_report"]["status"], "after_target")
        self.assertEqual(out["target_report"]["modeled_finish_term"], "T2")

    def test_disabled_target_is_reported_unavailable(self):
        data = fixture()
        data["scenario"]["graduation_term"] = "SUM"
        out = solve_selected_subset(data, [{"code": "B", "mandatory": True}], [], 0,
                                    {"T1": 6, "T2": 6}, assume_scheduled_enrollment=True)
        self.assertEqual(out["target_report"]["status"], "target_term_unavailable")

    def test_historical_prior_requires_explicit_opt_in_and_does_not_mean_passed(self):
        data = fixture("fail")
        data["catalog"]["relations"][0]["source_relation_type"] = "prior"
        args = (data, [{"code": "B", "mandatory": True}], [], 0, {"T1": 6, "T2": 6})
        with self.assertRaises(ValueError):
            solve_selected_subset(*args, assume_scheduled_enrollment=True)
        out = solve_selected_subset(*args, assume_scheduled_enrollment=True, enable_historical_prior=True,
                                    assumed_prior_evidence=["A"])
        self.assertTrue(out["result"]["schedule_accepted"])
        self.assertIn("prior_evidence_assumed_by_caller", out["limitations"])
        data["catalog"]["relations"][0]["source_relation_type"] = "prerequisite"
        with self.assertRaises(ValueError):
            solve_selected_subset(*args, assume_scheduled_enrollment=True, enable_historical_prior=True,
                                  assumed_prior_evidence=["A"])
