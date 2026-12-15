% =====================================================================
% student.lp : constraints and preferences stated by the student
%
% Kept apart from the regulation (extension.lp): these facts only narrow
% the set of valid plans or rank them; they never change a regulation rule.
%
% Student facts read here (all optional):
%   extra_sem (constant)  1 = summer/extra terms may be used, 0 = not
%   allow_summer(I)       the student opts into extra term I; without it the
%                         term stays empty for every course, including internships
%   skip(J)               term J is taken off (0 credits)
%   frozen(J)             term J holds only the courses locked in it (pin/2)
%   afail(E,F)            the student assumes that E is taken in future term F
%                         and failed: a fixed attempt (load, no credit)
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
#defined allow_summer/1.  #defined frozen/1.  #defined afail/2.

% Extra terms (e.g. summer) stay empty unless the student allows them.
extra_allowed  :- extra_sem != 0.
closed_term(I) :- I = t+1..horizon, extra_term(I), not extra_allowed.
empty(s(I))    :- closed_term(I).
empty(s(J))    :- skip(J), J > t.
empty(s(I))    :- extra_term(I), I > t, not allow_summer(I).

% A frozen term holds only its locked courses: A_J is a subset of L_J, the
% attempts of the courses pinned to J.
in(X, locked(J)) :- pin(E, J), base(X, E).
subseteq(s(J), locked(J)) :- frozen(J), J > t.

% An assumed failure is a fixed attempt X of course E in term F: the attempt
% after the recorded ones (E itself if none is recorded), in s(F), failed.
% It loads F and gives no credit; the next attempt follows it by (A2).
fixed_att(E, E, F)        :- afail(E, F), F > t, in(E, m), not hist(_, E).
fixed_att(rt(E, N), E, F) :- afail(E, F), F > t, in(E, m), hist(_, E),
                             N = #count{ X : hist(X, E) }.
fixed(X)          :- fixed_att(X, _, _).
in(X, s(F))       :- fixed_att(X, _, F).
base(X, E)        :- fixed_att(X, E, _).
status(X, failed) :- fixed(X).

% The student's own hard load limits. School reference bounds are only S11
% (extension.lp section 10). A student's minimum applies in every term.
sum(s(I), c, leq, X) :- load_cap(I, X), I > t.
sum(s(I), c, geq, X) :- sem_min(I, X), I > t.

% Pins and bans.  A pin does not make a course available: pinning a course
% into a term where it is not offered has no valid plan.  A pin holds an
% attempt of the course in its term (the assumed failure in that term, if any).
:- pin(E, I), not in(E, attempted(I)).
:- ban(E), placed(E, _).
:- ban(E, I), placed(E, I).

% A requested retake must be planned.
must(E) :- must_retake(E), retake_no(E, _).
in(rt(E, N), requested) :- must_retake(E), retake_no(E, N).
subseteq(requested, s).
% A requested course without a recorded attempt: some attempt of it lies in a future term.
:- must_retake(E), in(E, m), not hist(_, E), not placed(E, _).

% A declared major must be earned.
sum(int(H, ok), c, geq, L) :- student_major(H), map(l, H, L).

% Tuition budget.
sum(billed, fee, leq, B) :- budget_total(B).

% Interests (soft): score of each elective = sum of the weights of its tags.
named(E) :- pin(E, _).
named(E) :- interest(E, _), in(E, m).
score(E, S) :- in(E, el), S = #sum{ W, K : tag(E, K), interest(K, W) }, S != 0.
