term_parts(3).
term_part_type(1, regular).
term_part_type(2, regular).
term_part_type(3, summer).
extra_semester_type(summer).
scale(gpa_4, 0, 400).
scale_role(gpa_4, gpa).
default_scale(gpa_4).
scale(score_10, 0, 1000).
scale_role(score_10, score).
grade_min_score(score_10, a_plus, 950).
grade_points(gpa_4, a_plus, 400).
grade_points(score_10, a_plus, 975).
grade_passing(a_plus).
grade_in_gpa(gpa_4, a_plus).
grade_in_gpa(score_10, a_plus).
grade_min_score(score_10, a, 850).
grade_points(gpa_4, a, 400).
grade_points(score_10, a, 900).
grade_passing(a).
grade_in_gpa(gpa_4, a).
grade_in_gpa(score_10, a).
grade_min_score(score_10, b_plus, 800).
grade_points(gpa_4, b_plus, 350).
grade_points(score_10, b_plus, 825).
grade_passing(b_plus).
grade_in_gpa(gpa_4, b_plus).
grade_in_gpa(score_10, b_plus).
grade_min_score(score_10, b, 700).
grade_points(gpa_4, b, 300).
grade_points(score_10, b, 750).
grade_passing(b).
grade_in_gpa(gpa_4, b).
grade_in_gpa(score_10, b).
grade_min_score(score_10, c_plus, 650).
grade_points(gpa_4, c_plus, 250).
grade_points(score_10, c_plus, 675).
grade_passing(c_plus).
grade_in_gpa(gpa_4, c_plus).
grade_in_gpa(score_10, c_plus).
grade_min_score(score_10, c, 550).
grade_points(gpa_4, c, 200).
grade_points(score_10, c, 600).
grade_passing(c).
grade_in_gpa(gpa_4, c).
grade_in_gpa(score_10, c).
grade_min_score(score_10, d_plus, 500).
grade_points(gpa_4, d_plus, 150).
grade_points(score_10, d_plus, 525).
grade_passing(d_plus).
grade_in_gpa(gpa_4, d_plus).
grade_in_gpa(score_10, d_plus).
grade_min_score(score_10, d, 400).
grade_points(gpa_4, d, 100).
grade_points(score_10, d, 450).
grade_passing(d).
grade_in_gpa(gpa_4, d).
grade_in_gpa(score_10, d).
grade_min_score(score_10, f, 0).
grade_points(gpa_4, f, 0).
grade_points(score_10, f, 200).
grade_in_gpa(gpa_4, f).
grade_in_gpa(score_10, f).
cnt_rule(best_pass).
min_gpa(gpa_4, 250).
fee_rule(regular, 0, 6, 7563, 0, 6).
fee_rule(regular, 7, 9, 9625, 0, 9).
fee_rule(regular, 10, 12, 11688, 0, 12).
fee_rule(regular, 13, 18, 13750, 0, 18).
fee_rule(regular, 19, 99, 13750, 805, 18).
fee_rule(summer, 1, 99, 0, 1230, 0).
