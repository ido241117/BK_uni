% =====================================================================
% student.lp : constraints and preferences stated by the student
%
% Kept apart from the regulation (extension.lp): these facts only narrow
% the set of valid plans or rank them; they never change a regulation rule.
%
% Student facts read here (all optional):
%   extra_sem (constant)  1 = summer/extra terms may be used, 0 = not
%   allow_summer(I)       the student opts into extra term I; in an extra term
%                         without it, only courses with summer_course(E)
%                         (curriculum: may always use a summer, e.g. the
%                         internship) are scheduled
%   skip(J)               term J is taken off (0 credits)
%   sem_min(I,X), load_cap(I,X)  load of term I at least / at most X credits
%   pin(E,I)              course E must be scheduled in term I
%   ban(E), ban(E,I)      course E must not be scheduled (in term I)
%   must_retake(E)        retake course E (e.g. to improve its grade)
%   student_major(H)      the student declares major H
%   budget_total(B)       total future tuition at most B (money_scale units)
%   interest(K,W)         preference weight W for tag K (soft)
% =====================================================================

#const extra_sem = 0.

#defined skip/1.     #defined sem_min/2.  #defined load_cap/2.
#defined pin/2.      #defined ban/1.      #defined ban/2.
#defined must_retake/1.  #defined student_major/1.
#defined budget_total/1. #defined interest/2.
#defined allow_summer/1. #defined summer_course/1.

% Extra terms (e.g. summer) stay empty unless the student allows them.
extra_allowed  :- extra_sem != 0.
closed_term(I) :- I = t+1..horizon, extra_term(I), not extra_allowed.
empty(s(I))    :- closed_term(I).
empty(s(J))    :- skip(J), J > t.
:- extra_term(I), I > t, not allow_summer(I), placed(E, I), not summer_course(E).

% Load wishes: a narrower bound than the allowed one (extension.lp
% section 10).  A minimum applies only before the last used term.
sum(s(I), c, leq, X) :- load_cap(I, X), I > t.
sum(s(I), c, geq, X) :- sem_min(I, X), I > t, max_used(M), I < M.

% Pins and bans.  A pin does not make a course available: pinning a course
% into a term where it is not offered has no valid plan.
:- pin(E, I), not placed(E, I).
:- ban(E), placed(E, _).
:- ban(E, I), placed(E, I).

% A requested retake must be planned.
must(E) :- must_retake(E), retake_no(E, _).
in(rt(E, N), requested) :- must_retake(E), retake_no(E, N).
subseteq(requested, s).

% A declared major must be earned.
sum(int(H, ok), c, geq, L) :- student_major(H), map(l, H, L).

% Tuition budget.
sum(billed, fee, leq, B) :- budget_total(B).

% Interests (soft): score of each elective = sum of the weights of its tags.
named(E) :- pin(E, _).
named(E) :- interest(E, _), in(E, m).
score(E, S) :- in(E, el), S = #sum{ W, K : tag(E, K), interest(K, W) }, S != 0.
