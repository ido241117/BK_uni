% Toy instance: 9 modules, semesters 3 and 6 are summers.
credits(a1,3). credits(a2,3). credits(a3,3). credits(cap,3).
credits(b1,1). credits(b2,1). credits(e1,3). credits(e2,3). credits(e3,3).
offer(C,S) :- course(C), sem(S).
type(S,summer) :- sem(S), S \ 3 = 0.   type(S,regular) :- sem(S), S \ 3 != 0.
pre(a2,1,a1).  co(e3,1,a2).  pri(cap,1,a3).
need_upto(cap,12).  need_before(e2,6).
load_max(regular,9). load_max(summer,3). load_pref_min(6).
ext_req((pe;eng)).
g_pass(400). retake_policy(best). theta(2495). gp_scale(100).
band(0,399,0). band(400,499,10). band(500,549,15). band(550,649,20). band(650,699,25).
band(700,799,30). band(800,849,35). band(850,1000,40).
fee(regular,L,100*L) :- L = 0..9.   fee(summer,L,150*L) :- L = 0..3.
% groups
compulsory(g_comp). in_group(g_comp,(a1;a2;a3;cap)).
elective((g_b;g_e;g_free)).
in_group(g_b,(b1;b2)). in_group(g_e,(e1;e2;e3)). in_group(g_free,C) :- in_group(g_e,C).
min_count(g_b,1). max_count(g_b,1).
min_credits(g_e,3). min_credits(g_free,3).
total_req(19).
% student
hist_end(1). hist(a1,1,350). hist(a3,1,720).
default_expected(700). ext_true((pe;eng)).
