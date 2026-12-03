% =====================================================================
% bridge.lp : old adapter facts -> vocabulary of the new engine (study only)
%
% The new engine (planner/solvers/asp_opt/engine.lp) has no adapter.  For the
% ablation study it reads the facts of planner/solvers/asp/adapter.py through
% these rules, so old, patched and new see exactly the same data.  Every rule
% here only reads facts: grounding evaluates it fully, it adds no search.
% Loaded with old core/translate.lp, which turns the record (taken/2,
% result/2, grades) into status/2.
% Facts the two engines share (elective/1, pre/3, co/3, need_before/2,
% need_upto/2, load_cap/2, allow_summer/1, ...) are read as they are; only
% facts in another shape are translated here.
% Core rules of the study only (memory: asp-optimization-study); engines.py
% refuses inputs with facts this bridge does not translate.
% =====================================================================

hist_end(t).

% ---------- curriculum ------------------------------------------------
in(E,m)          :- group(G), in(E,G).                  % read by translate.lp
credits(C,Cr)    :- in(C,m), map(c,C,Cr).
compulsory(G)    :- group(G), not elective(G).
in_group(G,C)    :- group(G), in(C,G).
min_credits(G,L) :- elective(G), map(l,G,L).
max_credits(G,U) :- elective(G), map(u,G,U).
min_count(G,K)   :- elective(G), map(min_courses,G,K).
max_count(G,K)   :- elective(G), map(max_courses,G,K).
total_req(L)     :- map(l,total_degree,L).
% declared specialization (old student.lp: student_major/1 must be earned)
declared(H)      :- student_major(H).
major_min(L)     :- student_major(H), map(l,H,L).
major_list(H,C)  :- student_major(H), in(C,H).

% ---------- calendar and offering (old extension.lp sections 1, 7) ----
part(I,P) :- I = 1..horizon, enroll_part(Q), term_parts(K), P = ((I + Q - 2) \ K) + 1.
type(I,T) :- part(I,P), term_part_type(P,T).
slot_declared(C) :- offered_slot(C,_).
offer(C,I) :- in(C,m), sem(I), not slot_declared(C).
offer(C,I) :- offered_slot(C,P), part(I,P).

% ---------- loads ------------------------------------------------------
load_max(T,M)   :- load_bound(T,_,M).
formal_min(T,M) :- formal_load(T,M,_).

% ---------- summers: closed unless the student opts in (allow_summer/1) --
% (old student.lp; the study inputs carry no summer_course/1 facts)
skip(I)         :- empty(s(I)), I > t.

% ---------- record -----------------------------------------------------
g_pass(1).
hist(E,I,1)   :- taken(X,I), hist(X,E), status(X,passed).
hist(E,I,0)   :- taken(X,I), hist(X,E), status(X,failed).
enrolled(E,I) :- taken(X,I), hist(X,E), status(X,pending).

#defined offered_slot/2. #defined empty/1. #defined elective/1. #defined student_major/1.
