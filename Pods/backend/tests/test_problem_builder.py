import copy
import unittest

from pods.problem_builder import build_experimental_problem
from pods.academic import normalize_academic_data
from pods.experimental_planning import solve_selected_subset
from pods.group_rules_preview import compare_source_group_rules
from pods.progress import normalize_progress
from pods.solver_input import build_solver_input
from test_requirement_preview import draft
from test_solver_input import catalog


def rules():
    return {"scope": "candidate_source_group_rules_not_verified", "curriculum_code": "C2023", "groups": [
        {"source_group_id": "1", "status": "candidate", "candidate_rule": "all_listed_courses", "source_type": "MAIN"},
        {"source_group_id": "2", "status": "candidate", "candidate_rule": "free_credits_only", "source_type": "TUCHON_TUDO"},
        {"source_group_id": "0", "status": "separate_outside_curriculum", "candidate_rule": None, "source_type": "NGOAICTDT"},
    ]}


class ProblemBuilderTest(unittest.TestCase):
    def test_collects_required_courses_free_credits_and_keeps_limitations(self):
        result = build_experimental_problem(draft("fail"), rules())
        self.assertEqual(result["status"], "ready_for_experiment")
        self.assertEqual(result["selection"], [{"code": "A", "mandatory": True}])
        self.assertEqual(result["free_credits"], "6")
        self.assertIn("not_graduation_eligibility", result["limitations"])

    def test_unmatched_group_is_a_blocker_not_an_empty_requirement(self):
        comparison = rules()
        comparison["groups"][0]["status"] = "needs_review"
        result = build_experimental_problem(draft(), comparison)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("group_rule_unresolved", [b["code"] for b in result["blockers"]])

    def test_rejects_other_curriculum_and_duplicate_rule_ids(self):
        comparison = rules()
        comparison["curriculum_code"] = "OTHER"
        with self.assertRaises(ValueError):
            build_experimental_problem(draft(), comparison)
        comparison = rules()
        comparison["groups"].append(copy.deepcopy(comparison["groups"][0]))
        with self.assertRaises(ValueError):
            build_experimental_problem(draft(), comparison)

    def test_unassigned_progress_is_not_dropped(self):
        data = draft()
        data["student"]["rows_without_group_id"].append({"kind": "source_row", "group": {}, "course_code": "X",
                                                          "source_pass_flag": "0", "source_credits": 3})
        result = build_experimental_problem(data, rules())
        self.assertEqual(result["status"], "blocked")
        self.assertIn("progress_courses_without_group", [b["code"] for b in result["blockers"]])

    def test_completed_elective_does_not_inject_optional_courses(self):
        data = draft()
        data["student"]["conditional_progress_preview"]["groups"][0]["projected_remaining_if_counted"] = "0"
        comparison = rules()
        comparison["groups"][0]["candidate_rule"] = "select_from_list"
        result = build_experimental_problem(data, comparison)
        self.assertNotIn("A", [x["code"] for x in result["selection"]])

    def test_matched_required_group_never_drops_a_course_just_because_credits_are_met(self):
        p = normalize_progress({"code": "200", "data": [
            {"khoikienthucid": 1, "loainhomkhoikienthuc": "MAIN", "khoikienthucbatbuoc": "1",
             "tcyeucau": 3, "tcdat": 0, "mhyeucau": 0, "mhdat": 0, "mamonhoc": "A", "sotc": 3, "diemdat": "0"},
            {"khoikienthucid": 1, "loainhomkhoikienthuc": "MAIN", "khoikienthucbatbuoc": "1",
             "tcyeucau": 3, "tcdat": 0, "mhyeucau": 0, "mhdat": 0, "mamonhoc": "B", "sotc": 0, "diemdat": "0"},
        ]})
        public = {"code": "C2023", "subjectGroups": [{"id": 1, "requiredType": "B", "type": {"code": "MAIN"},
                    "details": [{"subject": {"code": "A"}}, {"subject": {"code": "B"}}]}]}
        cat = catalog()
        cat["courses"] = [{"code": "A", "credits": 3}, {"code": "B", "credits": 0}]
        cat["relations"] = []
        academic = normalize_academic_data([], [], "20261")
        data = build_solver_input(cat, p, "C2023", academic, {"terms": [{"code": "T1", "kind": "main"}]})
        problem = build_experimental_problem(data, compare_source_group_rules(p, public, "C2023"))
        self.assertEqual(problem["status"], "ready_for_experiment")
        solved = solve_selected_subset(data, problem["selection"], problem["groups"], problem["free_credits"], {"T1": 6})
        self.assertTrue(solved["result"]["schedule_accepted"])
        self.assertEqual(set(solved["result"]["result"]["terms"][0]["courses"]), {"A", "B"})
