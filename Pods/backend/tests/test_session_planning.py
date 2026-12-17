import copy
import unittest

from pods.academic import normalize_academic_data
from pods.progress import normalize_progress
from pods.session_planning import solve_session_experiment
from test_solver_input import catalog


def sample():
    cat = catalog()
    cat["courses"] = [{"code": "A", "name": "A", "credits": 3}, {"code": "B", "name": "B", "credits": 3}]
    rows = [{"khoikienthucid": 1, "tenkhoikienthuc": "Main", "loainhomkhoikienthuc": "MAIN",
             "khoikienthucbatbuoc": "1", "tcyeucau": 6, "tcdat": 0, "mhyeucau": 2, "mhdat": 0,
             "mamonhoc": c, "sotc": 3, "diemdat": "0"} for c in ("A", "B")]
    context = {"curriculum_code": "C2023", "progress": normalize_progress({"code": "200", "data": rows}),
               "academic": normalize_academic_data([], [], "20261"),
               "identity": {"scope": "response_field_consistency_only", "authentication_verified": False,
                            "curriculum_code": "C2023", "grades": {"status": "matching_fields"},
                            "schedule": {"status": "matching_fields"}, "progress": {"status": "unverified_no_embedded_identifier"}}}
    public = {"code": "C2023", "subjectGroups": [{"id": 1, "requiredType": "B", "type": {"code": "MAIN"},
              "details": [{"subject": {"code": c}} for c in ("A", "B")]}]}
    terms = [{"code": "20262", "enabled": True, "max_credits": 3},
             {"code": "20263", "enabled": False, "max_credits": 3},
             {"code": "20271", "enabled": True, "max_credits": 3}]
    return context, cat, public, terms


class SessionPlanningTest(unittest.TestCase):
    def test_default_soft_band_spreads_work_and_does_not_cap_at_18(self):
        context, cat, public, _ = sample()
        codes = [f"C{i}" for i in range(8)]
        cat["courses"] = [{"code": c, "name": c, "credits": 3} for c in codes]
        cat["relations"] = []
        rows = [{"khoikienthucid": 1, "tenkhoikienthuc": "Main", "loainhomkhoikienthuc": "MAIN",
                 "khoikienthucbatbuoc": "1", "tcyeucau": 24, "tcdat": 0, "mhyeucau": 8, "mhdat": 0,
                 "mamonhoc": c, "sotc": 3, "diemdat": "0"} for c in codes]
        context["progress"] = normalize_progress({"code": "200", "data": rows})
        public["subjectGroups"][0]["details"] = [{"subject": {"code": c}} for c in codes]
        terms = [{"code": "20262", "enabled": True, "max_credits": None},
                 {"code": "20271", "enabled": True, "max_credits": None}]
        result = solve_session_experiment(context, cat, public, terms, {})
        self.assertEqual(result["status"], "experimental_solution")
        self.assertEqual(sorted(len(t["courses"]) * 3 for t in result["terms"]), [9, 15])
        one_term = solve_session_experiment(context, cat, public, terms[:1], {})
        self.assertEqual(one_term["status"], "experimental_solution")
        self.assertEqual(len(one_term["terms"][0]["courses"]) * 3, 24)

    def test_allocates_in_order_without_disabled_summer(self):
        context, cat, public, terms = sample()
        result = solve_session_experiment(context, cat, public, terms, {})
        self.assertEqual(result["status"], "experimental_solution")
        self.assertEqual([t["code"] for t in result["terms"]], ["20262", "20271"])
        self.assertEqual(result["terms"][0]["courses"][0]["code"], "A")
        self.assertEqual(result["terms"][1]["courses"][0]["code"], "B")
        self.assertEqual(result["unverified_relation_count"], 1)

    def test_unknown_prior_is_not_ignored(self):
        context, cat, public, terms = sample()
        cat["relations"][0]["source_relation_type"] = "prior"
        result = solve_session_experiment(context, cat, public, terms, {})
        self.assertEqual(result["status"], "relations_or_inputs_need_review")

    def test_missing_sources_and_invalid_terms_do_not_produce_plan(self):
        context, cat, public, terms = sample()
        missing = copy.deepcopy(context)
        missing["academic"]["source_availability"]["schedule"] = False
        self.assertEqual(solve_session_experiment(missing, cat, public, terms, {})["status"], "missing_sources")
        for invalid in ([], [{"code": "20261", "enabled": True, "max_credits": 3}],
                        [{"code": "20262", "enabled": True, "max_credits": 2.5}]):
            with self.assertRaises(ValueError):
                solve_session_experiment(context, cat, public, invalid, {})


if __name__ == "__main__":
    unittest.main()
