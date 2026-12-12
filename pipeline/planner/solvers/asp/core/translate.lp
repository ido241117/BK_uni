% =====================================================================
% translate.lp : student record -> engine vocabulary
%
% This is the only file that reads the raw transcript.  It turns the
% transcript facts into the set/attempt vocabulary of extension.lp, so a new
% input format only needs a new translate.lp.  Student constraints and
% preferences (pins, bans, budget, ...) are in student.lp.
%
% Raw student facts read here:
%   taken(X,I)          attempt X was enrolled in term I (I <= t)
%   raw_score(X,V)      score of attempt X on the score scale, fixed-point
%                       (7.3 -> 730); it determines the grade band
%   map(g,X,G)          grade band of attempt X, used only when no raw score
%                       is known
%   result(X,S)         status (passed|failed) of an attempt graded without a
%                       score or band (e.g. a 0-credit condition course)
%   enroll_part_in(Q)   term part of the enrollment term (default 1)
%   external_progress(R,I,A)  amount A of external requirement R in term I
%
% Attempt objects:
%   E          first attempt of course E (E in m)
%   rt(E,K)    K-th retake of course E, i.e. attempt K+1   (K = 1,2,...)
%
% Exported vocabulary (used by extension.lp / optimize.lp):
%   enroll_part/1, in(X,s(I)) for I <= t, hist/2, base/2 (history part),
%   grade_of/2, status/2, in(E,ok(I)) for I <= t, retake_no/2, ext_have/3
% =====================================================================

#defined taken/2.          #defined result/2.
#defined enroll_part_in/1.  #defined external_progress/3.
#defined raw_score/2.      #defined grade_min_score/3.

% ---------- enrollment term part ----------------------------------------
enroll_part(Q) :- enroll_part_in(Q).
enroll_part(1) :- not enroll_part_in(_).
:- enroll_part_in(Q1), enroll_part_in(Q2), Q1 != Q2.

% ---------- history into the semester sets ------------------------------
:- taken(_, I), I > t.
in(X, s(I)) :- taken(X, I).

% ---------- attempts of a course ----------------------------------------
hist(E, E)        :- taken(E, _), in(E, m).
hist(rt(E, K), E) :- taken(rt(E, K), _).
base(X, E)        :- hist(X, E).

% rt(E,N) is the next attempt object of course E: after N earlier attempts
% (recorded, or fixed by an assumed failure in student.lp), the next one is
% attempt N+1 = rt(E,N).
prior(X, E) :- hist(X, E).
prior(X, E) :- fixed_att(X, E, _).
retake_no(E, N) :- prior(_, E), N = #count{ X : prior(X, E) }.

% ---------- grade --------------------------------------------------------
% Score -> band: the band whose lowest score is the largest one <= V.
% A score, when given, wins over the band map(g,X,G) of the same attempt.
has_score(X) :- taken(X, _), raw_score(X, _).
score_floor(X, M) :- has_score(X), raw_score(X, V), scale_role(S, score),
    M = #max{ Lo : grade_min_score(S, _, Lo), Lo <= V }.
grade_of(X, G) :- score_floor(X, M), scale_role(S, score),
    grade_min_score(S, G, M).
grade_of(X, G) :- taken(X, _), map(g, X, G), not has_score(X).

% ---------- status: passed / failed / pending ---------------------------
% The status map st of the formulation: the band decides; result/2 gives the
% status of an attempt without a band; no grade at all means pending.
status(X, passed)  :- taken(X, _), grade_of(X, G), grade_passing(G), not result(X, _).
status(X, failed)  :- taken(X, _), grade_of(X, G), not grade_passing(G), not result(X, _).
status(X, pending) :- taken(X, _), not grade_of(X, _), not result(X, _).
status(X, S)       :- taken(X, _), result(X, S).

% ---------- credited sets: the history part -----------------------------
% A course is credited in term I if an attempt of term I is passed or pending
% (pending attempts are treated as passed, as in the formulation).
in(E, ok(I)) :- taken(X, I), base(X, E), status(X, S), S != failed.

% ---------- external requirements progress ------------------------------
% ext_have(R,J,S): amount S of external requirement R reached by term J.
ext_have(R, J, S) :- external_requirement(R, _, _, _), J = 0..horizon,
    S = #sum{ A, I : external_progress(R, I, A), I <= J }.
