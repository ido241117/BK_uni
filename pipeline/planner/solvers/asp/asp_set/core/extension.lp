% =====================================================================
% extension.lp : the generic planning layer on top of encoding.lp
%
% Curriculum-, university- and student-independent.  It turns the facts of
%   policy facts   (grades, calendar shape, tuition, graduation; asp_set/policy.py)
%   adapter facts  (groups, credits, requisites, offering, majors, loads, ...)
%   translate.lp   (the student's record in engine vocabulary)
% into the semantics of an extended study regulation, expressed as far as
% possible with the set declarations of encoding.lp.
% Exogenous input is in exogenous.lp, student constraints and preferences in
% student.lp; objectives and output in optimize.lp.
%
% Load order (any order works in ASP; this is the dependency order):
%   encoding.lp extension.lp <policy facts> <adapter facts> translate.lp
%   exogenous.lp student.lp optimize.lp
% =====================================================================

#const t = 0.          % number of studied (fixed) terms
#const horizon = 18.   % planning horizon; the engine passes -c horizon=<...>

% Optional inputs: silence "undefined" warnings when a file omits them.
#defined group/1.            #defined elective/1.         #defined major_group/1.
#defined pre/3.              #defined co/3.
#defined recommended/2.      #defined need_before/2.      #defined need_upto/2.
#defined deadline/2.         #defined offered_slot/2.
#defined load_bound/3.       #defined formal_load/3.
#defined cnt_rule/1.         #defined min_gpa/2.          #defined fee_rule/6.
#defined soft_order/1.       #defined course_level/2.     #defined tag/2.
#defined elective_class/3.   #defined oh_pair/2.
#defined raw_score/2.        #defined scale_role/2.       #defined not_before/2.
#defined external_requirement/4.  #defined external_milestone/3.
#defined external_milestone/4.
% defined in exogenous.lp and student.lp
#defined offer_x/3.
#defined closed_term/1.      #defined must_retake/1.      #defined named/1.
#defined pin/2.              #defined ban/1.              #defined ban/2.
#defined interest/2.
#defined asked/1.            #defined choice/1.           #defined guest/2.
#defined slots/1.            #defined small_slot/1.

% =====================================================================
% 1. Calendar: semester type tau(i)
% =====================================================================
% Term 1 is the enrollment term, whose part is enroll_part/1 (translate.lp).
% Parts cycle 1..K with K = term_parts(K); term_part_type/2 (policy facts)
% names each part (e.g. regular / summer).
part(I, P) :- I = 1..horizon, enroll_part(Q), term_parts(K),
              P = ((I + Q - 2) \ K) + 1.
type(I, T) :- part(I, P), term_part_type(P, T).
extra_term(I) :- type(I, T), extra_semester_type(T).

% =====================================================================
% 2. Groups, attempts and the two attempt constraints (A1), (A2)
% =====================================================================
% group(G): a curriculum group whose credits are counted.  A group that is
% not an elective group is compulsory: all its courses must be credited.
% Major groups (major_group/1) are groups too, but their bound l(H) only
% decides whether the major is earned (section 5).
in(E, m)    :- group(G), in(E, G).
in(E, comp) :- group(G), in(E, G), not elective(G).
subseteq(comp, ok).

% Attempt objects: E is attempt 1 of course E, rt(E,K) is attempt K+1.
base(E, E) :- in(E, m).
att(E, E, 1)            :- in(E, s(_)), in(E, m).
att(E, rt(E, K), K + 1) :- in(rt(E, K), s(_)), base(rt(E, K), E).
map(c, X, C) :- base(X, E), X != E, map(c, E, C).

% (A1) every attempt object lives in at most one term.
empty(int(s(I), s(J))) :- I = 1..horizon, J = 1..horizon, I < J.

% Retakes.  The next attempt rt(E,N) of a course with earlier attempts
% (retake_no/2, translate.lp) is generated only when it has a reason: no
% recorded attempt is passed or pending, or the student requests it
% (student.lp).  This is a search restriction: one future retake per course
% is modelled.  An assumed failure (student.lp) is an earlier attempt too.
hist_failed(E) :- hist(_, E), not in(E, ok_hist).
hist_failed(E) :- fixed_att(_, E, _).
{ in(rt(E, N), s(I)) } :- hist_failed(E), retake_no(E, N), I = t+1..horizon.
{ in(rt(E, N), s(I)) } :- must_retake(E), not hist_failed(E), retake_no(E, N), I = t+1..horizon.
base(rt(E, N), E) :- in(rt(E, N), s(_)), in(E, m), retake_no(E, N).

% (A2) attempt K+1 of a course lies in a later term than attempt K.
:- att(E, X, K), att(E, Y, K + 1), in(X, s(I)), in(Y, s(J)), J <= I.

% A failed compulsory course must be retaken; this is already forced by
% comp <= ok.  must/1 only reports it (and ranks it in optimize.lp).
must(E) :- in(E, comp), hist_failed(E).

% placed(E,I): a planned attempt of course E is scheduled in term I (a fixed
% attempt of an assumed failure is not planned).
placed(E, I) :- in(X, s(I)), I > t, base(X, E), not fixed(X).
% attempted(I) = base(A_i), i > t: the courses with an attempt in future term I,
% planned or the fixed attempt of an assumed failure.  Every rule on an
% attempt ranges over this set, so it binds both alike.
in(E, attempted(I)) :- in(X, s(I)), I > t, base(X, E).

% =====================================================================
% 3. Status, counted attempt and credited sets
% =====================================================================
% Recorded attempts get their status in translate.lp; planned ones are pending.
status(X, pending) :- in(X, s(I)), I > t, not fixed(X).

% Value used to compare grades (the order on graded marks): the score if
% known, else the score value of the band, else 0 for an ungraded attempt.
gval(X, V) :- att(_, X, _), raw_score(X, V).
gval(X, P) :- att(_, X, _), not raw_score(X, _), grade_of(X, G),
              scale_role(S, score), grade_points(S, G, P).
gval(X, 0) :- att(_, X, _), not raw_score(X, _), not grade_of(X, _).

% The counted-attempt function is applied to two attempt sets (scopes):
%   plan  every attempt of the plan (record and planned attempts): cnt/2
%   rec   the recorded attempts only, i.e. the record ((A_i) for i <= t, g_t):
%         rec_cnt/2, used for the GPA of the record (section 12)
scope_att(plan, E, X, N) :- att(E, X, N).
scope_att(rec, E, X, N)  :- att(E, X, N), hist(X, E).
has_status(K, E, S) :- scope_att(K, E, X, _), status(X, S).

% cnt_rule(best_pass) (policy facts): the counted attempt of course E is
%   the passed attempt with the highest grade (later attempt on ties);
%   else the latest pending attempt; else the failed attempt with the
%   highest grade (later attempt on ties).
pass_top(K, E, V) :- cnt_rule(best_pass), has_status(K, E, passed),
    V = #max{ W, X : scope_att(K, E, X, _), status(X, passed), gval(X, W) }.
pass_no(K, E, N)  :- pass_top(K, E, V),
    N = #max{ M : scope_att(K, E, X, M), status(X, passed), gval(X, V) }.
pend_no(K, E, N)  :- cnt_rule(best_pass), not has_status(K, E, passed), has_status(K, E, pending),
    N = #max{ M : scope_att(K, E, X, M), status(X, pending) }.
fail_top(K, E, V) :- cnt_rule(best_pass), not has_status(K, E, passed),
    not has_status(K, E, pending), has_status(K, E, failed),
    V = #max{ W, X : scope_att(K, E, X, _), status(X, failed), gval(X, W) }.
fail_no(K, E, N)  :- fail_top(K, E, V),
    N = #max{ M : scope_att(K, E, X, M), status(X, failed), gval(X, V) }.

cnt_in(K, E, X) :- pass_no(K, E, N), scope_att(K, E, X, N).
cnt_in(K, E, X) :- pend_no(K, E, N), scope_att(K, E, X, N).
cnt_in(K, E, X) :- fail_no(K, E, N), scope_att(K, E, X, N).
cnt(E, X)     :- cnt_in(plan, E, X).
rec_cnt(E, X) :- cnt_in(rec, E, X).
cnt_status(E, S) :- cnt(E, X), status(X, S).

% Credited sets.  ok(I) = courses with a passed or pending attempt in term I
% (history part in translate.lp; a planned attempt is pending).  Hence
% ok = Pass u Pend of the formulation, i.e. the courses whose counted
% attempt is not failed.
in(E, ok(I))        :- in(X, s(I)), base(X, E), I > t, not fixed(X).
in(E, ok)           :- in(E, ok(I)).
in(E, ok_hist)      :- in(E, ok(I)), I <= t.
in(E, ok_before(J)) :- in(E, ok(I)), I < J, J = 1..horizon.     % S_{<J}
in(E, ok_by(J))     :- in(E, ok(I)), I <= J, J = 1..horizon.    % S_{<=J}

% =====================================================================
% 4. Group and degree credit accounting
% =====================================================================
% Compulsory groups count every credited member; an elective counts in at
% most one elective group (extra electives are left uncounted).
in(E, credit(G)) :- group(G), in(E, G), in(E, ok), not elective(G).
candidate(E, B)  :- elective(B), in(E, B), not in(E, comp).
{ eta(E, B) : candidate(E, B) } <= 1 :- candidate(E, _), in(E, ok).
in(E, credit(B)) :- elective(B), eta(E, B), in(E, ok).
in(E, credit(total_degree)) :- group(G), in(E, credit(G)).

% l and u are partial: each side is a constraint only when it is defined.
sum(credit(G), c, geq, L) :- group(G), map(l, G, L).
sum(credit(G), c, leq, U) :- group(G), map(u, G, U).
sum(credit(total_degree), c, geq, L) :- map(l, total_degree, L).
sum(credit(total_degree), c, leq, U) :- map(u, total_degree, U).
% An elective group has no maximum: a course beyond its need counts in another group that accepts
% it (guest/2) or in none (QD 285 art. 20.1; planner/model/allocation.py, rules 1-4).
% prior: an elective passed (or pending) or requested by the student; new: neither.
in(E, prior) :- in(E, m), not in(E, comp), in(E, ok_hist).
in(E, prior) :- in(E, m), not in(E, comp), asked(E).
in(E, new)   :- in(E, m), not in(E, comp), not in(E, prior).
% a free choice of the student must be planned
in(E, choices) :- choice(E).
subseteq(choices, ok).
% 1. no counted course is redundant: without it the group would miss its credits
has(B, C) :- eta(E, B), map(c, E, C).
:- has(B, C), map(l, B, L), L + C <= #sum{ W, E : eta(E, B), map(c, E, W) }.
% 2. a new course always counts (H2: m in S_i, i > t implies m is allocated)
in(E, planned_new) :- placed(E, _), in(E, new).
subseteq(planned_new, credit(total_degree)).
% 3. a new course does not count in B while a prior course of at least its credits could: one
%    that counts nowhere, or a member of B that counts in another group
has_new(B, C) :- eta(E, B), in(E, new), map(c, E, C).
:- in(E, prior), in(E, ok), not in(E, credit(total_degree)), candidate(E, B),
   map(c, E, C), has_new(B, D), D <= C.
:- in(E, prior), eta(E, A), candidate(E, B), not guest(B, E), A != B, map(c, E, C), has_new(B, D), D <= C.
% 4. slots fill any gap exactly, with one remainder slot at most: no new course overshoots
:- slots(B), has_new(B, _), map(l, B, L), L < #sum{ W, E : eta(E, B), map(c, E, W) }.
:- slots(B), 2 <= #count{ E : eta(E, B), small_slot(E) }.

% =====================================================================
% 5. Majors (major groups; a derived property, not a constraint)
% =====================================================================
% Major H is earned when the credited courses of H reach l(H).  A declared
% major turns this into a constraint (student.lp).
major_credits(H, C) :- major_group(H),
    C = #sum{ Cr, E : in(E, H), in(E, ok), map(c, E, Cr) }.
major_earned(H) :- major_credits(H, C), map(l, H, L), C >= L.

% =====================================================================
% 6. Requisites.  Each relation is one clause with a set of options
%    (any_of); a course with an attempt in term J (attempted(J)) needs, for
%    every clause, one option
% =====================================================================
%   pre(C,G,A): credited (passed or pending) in an earlier term
%   co(C,G,A):  credited in an earlier term or in term J
pre_ok(C, G, J) :- pre(C, G, A), in(A, ok_before(J)).
co_ok(C, G, J)  :- co(C, G, A),  in(A, ok_by(J)).
:- pre(C, G, _), in(C, attempted(J)), not pre_ok(C, G, J).
:- co(C, G, _),  in(C, attempted(J)), not co_ok(C, G, J).

% recommended(B,A): A should be credited in an earlier term than B.  A plan
% that places B without it is kept but has kn_broken(B,A), ranked in
% optimize.lp (a soft prerequisite, not a regulation constraint).
kn_broken(B, A) :- recommended(B, A), placed(B, J), not in(A, ok_before(J)).

% =====================================================================
% 7. Offering function Offer(i, m)
% =====================================================================
% offered_slot(E,P): E runs in part P of every year.  Undeclared = always.
% offer_x(E,I,V) (exogenous.lp) overrides the regulation's value for term I.
offer(E, I) :- offered_slot(E, P), part(I, P).
declared(E)       :- offered_slot(E, _).
offer(E, I) :- in(E, m), not declared(E), I = 1..horizon.
offered(E, I) :- offer(E, I), not offer_x(E, I, false).
offered(E, I) :- offer_x(E, I, true).

in(X, noff(I)) :- base(X, E), I = t+1..horizon, not offered(E, I).
empty(int(noff(I), s(I))) :- I = t+1..horizon.

% =====================================================================
% 8. Credit milestones
% =====================================================================
% not_before(E, J) (adapter): course E may be taken from term J on.  This is
% the course-level rule of the data (planning.level_min_year): a course of
% level L from study year y(L), the study year counted from the cohort.
:- not_before(E, J), in(E, attempted(I)), I < J.

% Only courses that count in a group accumulate credits.
% need_before(E, Min): Min credits credited strictly before E's term
% (S_{<J}).  The course-level rule when the data gives credit thresholds
% (planning.year_credit_thresholds).
:- need_before(E, Min), in(E, attempted(J)),
   not Min <= #sum{ C, A : in(A, ok_before(J)), in(A, credit(total_degree)), map(c, A, C) }.

% need_upto(C, Min): when C is in term J, the credits credited up to and
% including term J, C itself excluded, reach Min (S_{<=J} minus C).
in(E, ok_through(C, J)) :-
    need_upto(C, _), in(E, ok_by(J)), in(E, credit(total_degree)), E != C.
sum(ok_through(C, J), c, geq, Min) :-
    need_upto(C, Min), in(C, attempted(J)).

% =====================================================================
% 9. Deadlines
% =====================================================================
% deadline(G, J): every course of set G is credited (passed or pending) by
% term J, i.e. G <= S_{<=J}.
subseteq(G, ok_by(J)) :- deadline(G, J).

% =====================================================================
% 10. Term loads
% =====================================================================
% formal_load(Type, Min, Max): the school's REFERENCE load (soft S11), not a cap.
% A regular term before the last used one has a deficit below Min; every term
% (including the last) has an excess above Max. Only load_cap/2 in student.lp is hard.
used(I)     :- in(_, s(I)), I > t.
max_used(M) :- used(_), M = #max{ I : used(I) }.

% Finite search/grounding domain, separate from both reference and student limits:
% one future attempt per course can contribute at most all curriculum credits to a term.
course_load_domain(Max) :- Max = #sum{ Cr,E : in(E, m), map(c, E, Cr) }.
term_max(I, Max) :- I = t+1..horizon, load_cap(I, Max).
term_max(I, Max) :- I = t+1..horizon, not load_cap(I, _), course_load_domain(Max).
sum_dom(s(I),  c, 0, Max) :- term_max(I, Max).
sum_dom(ok(I), c, 0, Max) :- term_max(I, Max).

deficit(I, Min - C) :- I = t+1..horizon, type(I, T), formal_load(T, Min, _),
                       max_used(M), I < M, sum_val(s(I), c, C), C < Min.
excess(I, C - Max) :- I = t+1..horizon, type(I, T), formal_load(T, _, Max),
                     sum_val(s(I), c, C), C > Max.

semester_credits(I, C) :- used(I), sum_val(s(I), c, C).
semester_credits(I, C) :- I = 1..t, in(_, s(I)),
    C = #sum{ Cr, X : in(X, s(I)), map(c, X, Cr) }.
semester_earned(I, C)  :- used(I), sum_val(ok(I), c, C).
semester_earned(I, C)  :- I = 1..t, in(_, s(I)),
    C = #sum{ Cr, E : in(E, ok(I)), map(c, E, Cr) }.

% Attempted credits of the whole plan.
in(X, planned) :- in(X, s(I)), I > t, not fixed(X).
plan_cap(H) :- H = #sum{ Mx, I : term_max(I, Mx), not closed_term(I) }.
sum_dom(planned, c, 0, H) :- plan_cap(H).
total_planned(T)   :- sum_val(planned, c, T).
total_attempted(T) :- total_planned(T).

% Implied credit bound (search speed only; changes no answer): the future
% terms must carry at least the degree minimum minus the credited history.
hist_cr(H) :- H = #sum{ C, E : in(E, ok_hist), in(E, m), map(c, E, C) }.
plan_lb(L - H) :- map(l, total_degree, L), hist_cr(H).
in(I, future_term) :- I = t+1..horizon.
map(load, I, V)    :- sum_val(s(I), c, V), I > t.
sum(future_term, load, geq, B) :- plan_lb(B), B > 0.

% =====================================================================
% 11. Degree completion
% =====================================================================
group_met(G) :- group(G), map(l, G, L),
    L <= #sum{ C, E : in(E, credit(G)), map(c, E, C) }.
any_group_unmet :- group(G), map(l, G, _), not group_met(G).   % l is partial

% u(total_degree) is partial, so the total is a plain sum (no sum_dom).
total_credit(S) :- S = #sum{ C, E : in(E, credit(total_degree)), map(c, E, C) }.
total_met :- map(l, total_degree, L), total_credit(S), S >= L.

degree_complete :- total_met, not any_group_unmet.

% =====================================================================
% 12. GPA (credit-weighted, over the counted attempts)
% =====================================================================
% Definition 4 counts the modules whose counted attempt has a graded mark.
% gpa/1,2 is the GPA of the record: the counted attempt among the recorded
% attempts (rec_cnt/2), so it does not depend on the plan (a planned retake
% is ungraded and would otherwise hide a recorded grade).
gpa_attempt(E, X, Scale) :-
    rec_cnt(E, X), grade_of(X, G), grade_in_gpa(Scale, G), grade_points(Scale, G, _).
% On the score scale a raw score is used as is; the band's score value is
% the fallback when only the band is known.
raw_points(Scale, X) :- gpa_attempt(_, X, Scale), scale_role(Scale, score), raw_score(X, _).
effective_points(Scale, X, P) :-
    gpa_attempt(_, X, Scale), grade_of(X, G), grade_points(Scale, G, P),
    not raw_points(Scale, X).
effective_points(Scale, X, V) :- raw_points(Scale, X), raw_score(X, V).

gpa_den(Scale, D) :- scale(Scale, _, _),
    D = #sum{ C, E : gpa_attempt(E, X, Scale), map(c, E, C) }.
gpa_num(Scale, N) :- scale(Scale, _, _),
    N = #sum{ C*P, E : gpa_attempt(E, X, Scale), map(c, E, C),
                       effective_points(Scale, X, P) }.
% Rounded half-up once, after the weighted sum.
gpa(Scale, G) :- gpa_den(Scale, D), D > 0, gpa_num(Scale, N),
                 G = (2*N + D) / (2*D).
gpa(G) :- default_scale(Scale), gpa(Scale, G).

% Graduation GPA: a report, not a constraint.  Every future attempt is
% ungraded, so a bound on the GPA has the same value on every completion of
% the record: as a constraint it would reject all plans or none.
% gpa_requirement_impossible: even the best case (every open course at the
% top grade) misses min_gpa/2.  gpa_required_avg/1 reports the average the
% open credits must reach.
open_course(E)    :- hist(X, E), status(X, pending).
planned_retake(E) :- in(rt(E, _), s(I)), I > t.
planned_course(E) :- in(E, s(I)), I > t, in(E, m), not hist(E, E).
planned_course(E) :- planned_retake(E).
optimistic(E) :- planned_course(E).
optimistic(E) :- open_course(E).

max_points(S, M) :- default_scale(S),
    M = #max{ P : grade_in_gpa(S, G), grade_points(S, G, P) }.
future_best(E, P) :- optimistic(E), default_scale(S), max_points(S, P).

kept_num(N) :- default_scale(S),
    N = #sum{ C*P, E : gpa_attempt(E, X, S), map(c, E, C),
                       effective_points(S, X, P), not optimistic(E) }.
kept_den(D) :- default_scale(S),
    D = #sum{ C, E : gpa_attempt(E, X, S), map(c, E, C), not optimistic(E) }.
fut_num(F) :- F = #sum{ C*P, E : optimistic(E), map(c, E, C), future_best(E, P) }.
fut_den(F) :- F = #sum{ C, E : optimistic(E), map(c, E, C), future_best(E, _) }.

best_num(N) :- kept_num(K), fut_num(F), N = K + F.
best_den(D) :- kept_den(K), fut_den(F), D = K + F.
gpa_best_case(G) :- best_den(D), D > 0, best_num(N), G = (2*N + D) / (2*D).

gpa_requirement_impossible :- min_gpa(S, Min), default_scale(S),
    gpa_best_case(G), G < Min.

gpa_target_raw(R) :-
    min_gpa(S, Min), default_scale(S), kept_num(K), kept_den(KD),
    fut_den(F), F > 0,
    Need = (2*Min*(KD + F) - (KD + F) + 1) / 2,
    R = (Need - K + F - 1) / F.
gpa_required_avg(R) :- gpa_target_raw(R), R >= 0.
gpa_required_avg(0) :- gpa_target_raw(R), R < 0.
gpa_required_avg(0) :- gpa_already_satisfied, fut_den(0).
gpa_already_satisfied :- gpa_target_raw(R), R <= 0.
gpa_already_satisfied :- min_gpa(S, Min), default_scale(S), fut_den(0),
    gpa_best_case(G), G >= Min.

% =====================================================================
% 13. External requirements (reported, not scheduled) and readiness
% =====================================================================
% Outside the formulation: they never change a plan.  external_requirement/4,
% external_milestone/3,4 (policy facts), ext_have/3 (translate.lp).
% "end_of_year Y" falls on the last part of the Y-th academic year.
ext_deadline(R, Y, K*Y - (Q - 1), Min) :-
    external_milestone(R, end_of_year, Y, Min), enroll_part(Q), term_parts(K).

ext_missed(R, Y) :- external_requirement(R, _, _, blocking),
    ext_deadline(R, Y, J, Min), J <= t, ext_have(R, J, S), S < Min.
ext_pending(R, Y, Min - S) :- external_requirement(R, _, _, blocking),
    ext_deadline(R, Y, J, Min), J > t, ext_have(R, t, S), S < Min.
graduation_blocked(R) :- external_requirement(R, _, _, blocking),
    external_milestone(R, graduation, Min), ext_have(R, t, S), S < Min.

ready_to_graduate :- degree_complete, not graduation_blocked(_),
    not ext_missed(_, _), not gpa_requirement_impossible.

% =====================================================================
% 14. Tuition
% =====================================================================
% fee_rule(Type, Min, Max, Base, Rate, Over) (policy facts): for
% Min <= credits <= Max the fee is Base + Rate * max(0, credits - Over).
% A term with 0 credits (skipped) costs nothing.
fee(I, F) :- semester_credits(I, C), I > t, C > 0, type(I, Type),
    fee_rule(Type, Min, Max, Base, _, Over), C >= Min, C <= Max, C <= Over,
    F = Base.
fee(I, F) :- semester_credits(I, C), I > t, C > 0, type(I, Type),
    fee_rule(Type, Min, Max, Base, Rate, Over), C >= Min, C <= Max, C > Over,
    F = Base + Rate * (C - Over).
:- fee(I, F1), fee(I, F2), F1 < F2.
% Tuition is optional: without any fee_rule/6 there is no fee.  When fee
% rules exist, a billed term without a matching rule is rejected.
tuition_known :- fee_rule(_, _, _, _, _, _).
:- tuition_known, semester_credits(I, C), I > t, C > 0, not fee(I, _).
in(I, billed)  :- fee(I, _).
map(fee, I, F) :- fee(I, F).

% =====================================================================
% 15. Earliest possible term (static; ignores loads and milestones)
% =====================================================================
% can_at(E,J): course E could be placed in open future term J if every
% requisite clause has an option that could be credited in an earlier term
% (prerequisite) or by term J (corequisite).
open_term(J)       :- J = t+1..horizon, not closed_term(J).
could_before(A, J) :- in(A, ok_hist), open_term(J).
could_before(A, J) :- can_at(A, I), open_term(J), I < J.
could_by(A, J)     :- could_before(A, J).
could_by(A, J)     :- can_at(A, J).

need(E, pre(G))  :- pre(E, G, _).
need(E, co(G))   :- co(E, G, _).
need_count(E, N) :- in(E, m), N = #count{ R : need(E, R) }.

met(E, pre(G), J) :- pre(E, G, A), could_before(A, J).
met(E, co(G), J)  :- co(E, G, A),  could_by(A, J).

can_at(E, J) :- in(E, m), open_term(J), offered(E, J), need_count(E, N),
                N <= #count{ R : met(E, R, J) }.
ready_by(E, J) :- can_at(E, I), open_term(J), I <= J.

% =====================================================================
% 16. Soft ordering (reported here, ranked in optimize.lp)
% =====================================================================
% soft_order(F) (policy facts): a planned course should not be taken while a
% course with a smaller value of attribute map(F,E,V) -- one that could
% already have been taken by then -- is postponed to a later term.
map(level, E, L) :- course_level(E, L).
order_key(E, F, V)     :- soft_order(F), map(F, E, V), in(E, m).
key_postponed(F, V, J) :- order_key(E, F, V), placed(E, I),
                          J = t+1..I-1, ready_by(E, J).
order_violation(X, F, V) :- in(X, s(J)), J > t, base(X, E), order_key(E, F, W),
                            key_postponed(F, V, J), V < W.

% =====================================================================
% 17. Tags, offering history, elective slots and symmetry breaking
% =====================================================================
% Every major group is a tag of its courses, and every elective is tagged
% with its own id (scored against interest/2 in student.lp).
in(E, el)  :- elective(G), in(E, G).
tag(E, H)  :- major_group(H), in(E, H).
tag(E, E)  :- in(E, el).

% oh_pair(E,I) (adapter): term I is in a part of the year where E has not run
% in the recorded history; placing E there is oh(E,I), ranked in optimize.lp.
oh(E, I) :- oh_pair(E, I), placed(E, I).

% elective_class(E,K,R) (curriculum): electives of class K are
% interchangeable.  For a student who has not singled any of them out, only
% the plan using the lowest-ranked members, in non-decreasing term order, is
% kept.  This removes permutations and keeps at least one optimal plan.
singled(E) :- named(E).
singled(E) :- hist(_, E).
singled(E) :- fixed_att(_, E, _).
singled(E) :- ban(E).
singled(E) :- ban(E, _).
singled(E) :- must_retake(E).
singled(E) :- asked(E).
singled(E) :- offer_x(E, _, _).
sym_free(E)     :- elective_class(E, _, _), not singled(E).
placed_by(E, J) :- sym_free(E), placed(E, I), J = I..horizon.
:- elective_class(A, K, RA), elective_class(B, K, RB), RA < RB,
   sym_free(A), sym_free(B), placed(B, J), not placed_by(A, J).

elective_slot(E, G)  :- in(E, s(I)), I > t, in(E, el), not named(E),
                        eta(E, G).
slot_option(E, A)    :- elective_slot(E, _), elective_class(E, K, _),
                        elective_class(A, K, _), A != E, sym_free(A),
                        not in(A, ok).
interest_match(E, K) :- elective_slot(E, _), tag(E, K), interest(K, _), K != E.

% Course notes (curriculum map(note,E,Text)) for planned courses.
course_note(E, Text) :- map(note, E, Text), placed(E, _).
