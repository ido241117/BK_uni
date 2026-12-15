% ============================ optimized.lp ===========================
% Plan generation for the core rules of the ablation study, written for
% speed.  Same vocabulary and the same answers (best goal values) as
% engine.lp in generate mode on the study inputs, which it is tested
% against (evaluation/asp_speed_study).  No check / repair / explain modes:
% there are no enf/2 switches, every rule is a hard constraint.
%
% Core rules: credits, compulsory and elective groups, total credits, the
% record (passed / failed / pending), prerequisite, corequisite, offering
% (+ exceptions), course level by year (not_before), credit milestones
% (need_before, need_upto), soft school reference load (+ hard personal cap), closed summers
% and skipped terms, pins, bans, the declared specialization (declared/1,
% major_min/1, major_list/2: the credits of its list must be earned, as in
% engine.lp), retakes (a failed course is planned again;
% a requested retake, must_retake/1, is planned once more even when passed,
% and then adds load but no credits).  Since 2026-12-02 also the request
% rules CP-SAT has (planner/solvers/cp_sat/cpsat/solver.py): a student's minimum for a
% term (sem_min/2, in every term), frozen terms (frozen/1: only
% pinned courses), assumed failures (afail(C,F): C is taken in F and failed,
% its credits load F, it is retaken after F).  A pin of a passed course
% arrives as a requested retake (facts.with_pinned_retakes); every school
% rule applies to pins.  Goals s1, s2, s11 through goal(Id,P).
% attempt(C,S,N): the plan takes course C in term S as its N-th attempt
% (N > 1 is a retake).
%
% What makes it fast (each item is measured in the study):
%  O1 static pruning: a (course, term) cell exists only when offering,
%     summers, skips, bans, the level rule and the earliest term allowed
%     by the prerequisite chains permit it (all computed by the grounder);
%  O2 one choice per course, at most one term: { take(C,S) : cell } 1;
%  O3 the record is constant: credited record courses are folded into
%     numbers, only planned courses carry "credited by term S" atoms,
%     carried forward one term at a time;
%  O4 goals as thresholds: S1 counts the terms up to the last used one,
%     S11 counts the missing credits one by one, S2 counts the credits
%     above a lower bound LB computed by the grounder (compulsory credits
%     still open plus the minimum each elective group still needs, plus
%     the requested retakes, which are always planned).  When
%     LB is reached the S2 cost is 0 and needs no proof;
%  O5 interchangeable electives (same credits, groups and cells, no
%     relation, milestone or record) are used in name order;
%  O6 implied S1 bound: when the load caps up to term T cannot hold LB
%     credits, the plan must use a term after T.
% S1 participates after S11: the last used term then equals the
% graduation term of engine.lp (proof in docs/main.tex, the optimized
% encoding section).
% =====================================================================

sem(1..horizon).
plan(S)   :- sem(S), hist_end(T), S > T.
course(C) :- credits(C,_).
offered(C,S) :- offer(C,S), not offer_x(C,S,false).
offered(C,S) :- offer_x(C,S,true).

% ---------- the record (constant) ------------------------------------
rec(C) :- hist(C,_,G), g_pass(P), G >= P.                 % passed
rec(C) :- enrolled(C,_).                                  % pending = passed
open_c(C) :- course(C), not rec(C).                       % may be planned
rec_cr(H) :- H = #sum{ Cr,C : rec(C), credits(C,Cr) }.
% requested retake of a passed or pending course: planned, never credited again
rtk(C) :- must_retake(C), rec(C).
plannable(C) :- open_c(C).
plannable(C) :- rtk(C).
comp(C) :- compulsory(G), in_group(G,C).

% ---------- O1 static cells ------------------------------------------
closed_summer(S) :- plan(S), type(S,summer), not allow_summer(S).
closed(S) :- closed_summer(S).
closed(S) :- plan(S), skip(S).
closed(S) :- plan(S), frozen(S).
% open_for(C,S): term S may hold course C (a frozen term only its pins, with summer registration)
open_for(C,S) :- plannable(C), plan(S), not closed(S).
open_for(C,S) :- plannable(C), pin(C,S), frozen(S), not skip(S), not closed_summer(S).
usable(S) :- open_for(_,S).
% slot0(C,S): a term an attempt of C may use; the assumed failure must lie in one too (below)
slot0(C,S) :- open_for(C,S), offered(C,S), not ban(C,S), not too_early(C,S).
cell0(C,S) :- slot0(C,S), not afail_early(C,S).
too_early(C,S) :- plannable(C), plan(S), not_before(C,J), S < J.
afail_early(C,S) :- plannable(C), plan(S), afail(C,F), S <= F.  % retaken after the failure
% earliest term: every prerequisite clause has an option credited before S,
% every corequisite clause one credited by S (loads and milestones ignored,
% so this only removes impossible cells)
could_before(A,S) :- rec(A), plan(S).
could_before(A,S) :- cell(A,S2), plan(S), S2 < S.
could_by(A,S)     :- could_before(A,S).
could_by(A,S)     :- cell(A,S).
need(C,pre(K))  :- pre(C,K,_).
need(C,co(K))   :- co(C,K,_).
met(C,pre(K),S) :- pre(C,K,A), could_before(A,S).
met(C,co(K),S)  :- co(C,K,A), could_by(A,S).
need_n(C,N) :- plannable(C), N = #count{ R : need(C,R) }.
cell(C,S) :- cell0(C,S), need_n(C,N), N <= #count{ R : met(C,R,S) }.

% ---------- O2 variables ---------------------------------------------
{ take(C,S) : cell(C,S) } 1 :- plannable(C).
planned(C) :- take(C,_).
:- must_retake(C), not planned(C).                       % requested retake
tries(C,K) :- planned(C), K = #count{ S : hist(C,S,_) ; S : enrolled(C,S) ; S : afail(C,S) }.
attempt(C,S,K+1) :- take(C,S), tries(C,K).
done(C) :- rec(C).
done(C) :- planned(C).
{ eta(C,G) : elective(G), in_group(G,C), not comp(C) } 1 :- done(C).

% ---------- O3 credited by term S (planned courses only) --------------
by(C,S) :- take(C,S), open_c(C).                         % a retake of a passed course adds none
by(C,S) :- by(C,S-1), plan(S).

% ---------- attempts -----------------------------------------------------
% att(C,S): C has an attempt in term S, planned (take) or the assumed failure (fixed: load, no
% credits). The rules on an attempt below range over att, so they bind both alike.
fixed(C,S) :- afail(C,S), plan(S).
att(C,S) :- take(C,S).
att(C,S) :- fixed(C,S).
:- fixed(C,S), not slot0(C,S).            % the cells hold the rules pruned into them

% ---------- temporal rules ---------------------------------------------
pre_ok(C,K,S) :- pre(C,K,A), rec(A), att(C,S).
pre_ok(C,K,S) :- pre(C,K,A), by(A,S-1), att(C,S).
co_ok(C,K,S)  :- co(C,K,A), rec(A), att(C,S).
co_ok(C,K,S)  :- co(C,K,A), by(A,S), att(C,S).
:- att(C,S), pre(C,K,_), not pre_ok(C,K,S).
:- att(C,S), co(C,K,_),  not co_ok(C,K,S).
:- att(C,S), need_before(C,Q), rec_cr(H),
   #sum{ Cr,D : by(D,S-1), credits(D,Cr) } < Q - H.
own_rec(C,X) :- rtk(C), credits(C,X).                   % C itself never counts for C
own_rec(C,0) :- open_c(C).
:- att(C,S), need_upto(C,Q), rec_cr(H), own_rec(C,X),
   #sum{ Cr,D : by(D,S), D != C, credits(D,Cr) } < Q - H + X.
:- pin(C,S), not att(C,S).                % a pin in the failure's term is that attempt

% ---------- loads ------------------------------------------------------
% fixed load: the assumed failure (att above) loads its term, no credits
% Only an explicit student cap is hard. Without one, school overload remains admissible.
cap(S,M) :- plan(S), load_cap(S,M).
:- cap(S,M), M < #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) }.
% a student's minimum for a term, in every term
:- sem_min(S,M), plan(S),
   M > #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) }.

% ---------- graduation requirements -----------------------------------
:- comp(C), open_c(C), not planned(C).
counted(C) :- comp(C), done(C).
counted(C) :- eta(C,_).
:- elective(G), min_credits(G,K), K > #sum{ Cr,C : eta(C,G), credits(C,Cr) }.
:- elective(G), max_credits(G,K), K < #sum{ Cr,C : eta(C,G), credits(C,Cr) }.
% a capped group may not be exceeded: its passed and planned credits stay within the cap
:- gcap(G,K), K < #sum{ Cr,C : in_group(G,C), done(C), credits(C,Cr) }.
:- total_req(K), K > #sum{ Cr,C : counted(C), credits(C,Cr) }.
% declared specialization: the credits of its course list must be earned
:- declared(H), major_min(K), K > #sum{ Cr,C : major_list(H,C), done(C), credits(C,Cr) }.
:- planned(C), open_c(C), not counted(C).                 % no unallocated course

% ---------- O5 interchangeable electives ------------------------------
related(C) :- pre(C,_,_).  related(C) :- co(C,_,_).
related(A) :- pre(_,_,A).  related(A) :- co(_,_,A).
related(C) :- need_before(C,_).  related(C) :- need_upto(C,_).
related(C) :- pin(C,_).  related(C) :- offer_x(C,_,_).  related(C) :- hist(C,_,_).
related(C) :- afail(C,_).
symc(C) :- open_c(C), elective(G), in_group(G,C), not comp(C), not related(C).
differ(A,B) :- symc(A), symc(B), A != B, credits(A,X), credits(B,Y), X != Y.
differ(A,B) :- symc(A), symc(B), A != B, in_group(G,A), not in_group(G,B).
differ(A,B) :- symc(A), symc(B), A != B, in_group(G,B), not in_group(G,A).
differ(A,B) :- symc(A), symc(B), A != B, major_list(H,A), not major_list(H,B).
differ(A,B) :- symc(A), symc(B), A != B, major_list(H,B), not major_list(H,A).
differ(A,B) :- symc(A), symc(B), A != B, cell(A,S), not cell(B,S).
differ(A,B) :- symc(A), symc(B), A != B, cell(B,S), not cell(A,S).
same(A,B) :- symc(A), symc(B), A < B, not differ(A,B).
next(A,B) :- same(A,B), not between(A,B).
between(A,B) :- same(A,X), same(X,B).
take_by(A,S) :- symc(A), take(A,S).
take_by(A,S) :- take_by(A,S-1), plan(S), symc(A).
:- next(A,B), take(B,S), not take_by(A,S).

% ---------- O4 goals as thresholds -------------------------------------
% S1: late(S) = some course is planned in S or later; the number of late
% terms is the graduation term minus the record's last term.
late(S) :- take(_,S).
late(S) :- fixed(_,S).
late(S) :- late(S+1), plan(S).
#minimize{ 1@P,S : late(S), goal(s1,P) }.
% O6 implied S1 bound (true in every valid plan): if the load caps of the
% terms up to T sum to less than LB, some course comes after T.
uncapped(S) :- usable(S), not cap(S,_).
uncapped_upto(T) :- uncapped(S), plan(T), S <= T.
cap_upto(T,K) :- plan(T), not uncapped_upto(T), K = #sum{ M,S : cap(S,M), S <= T }.
late(T+1) :- cap_upto(T,K), lb(B), K < B, plan(T+1).

% S11: deviation from the school reference on both sides, fixed failed attempts included.
short(S,V) :- plan(S), type(S,Ty), formal_min(Ty,M), V = 1..M, late(S+1),
              #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) } <= M - V.
ref_load(S,L) :- plan(S), L = #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) }.
excess(S,L-M) :- plan(S), type(S,Ty), formal_max(Ty,M), ref_load(S,L), L > M.
#minimize{ 1@P,S,V : short(S,V), goal(s11,P) }.
#minimize{ D@P,S : excess(S,D), goal(s11,P) }.

% S2: planned credits above the lower bound LB.
fc(F) :- F = #sum{ Cr,C : comp(C), open_c(C), credits(C,Cr) }.
free_in(G,C) :- elective(G), in_group(G,C), rec(C).        % count for G
free_in(G,C) :- elective(G), in_group(G,C), comp(C).       % without cost
gc(G,X) :- elective(G), in_group(G,C), open_c(C), not comp(C), credits(C,X).
cmin(G,X) :- gc(G,_), X = #min{ Y : gc(G,Y) }.
uni(G) :- gc(G,_), #count{ Y : gc(G,Y) } = 1.
free_cr(G,H) :- elective(G), H = #sum{ Cr,C : free_in(G,C), credits(C,Cr) }.
rc(G,R) :- free_cr(G,H), R = #max{ 0 ; L - H : min_credits(G,L) }.
rq(G,M) :- rc(G,R), uni(G), cmin(G,X), M = (R + X - 1) / X.
need_g(G,N) :- rq(G,M), cmin(G,X), N = X * M.
need_g(G,R) :- rc(G,R), gc(G,_), not uni(G).
need_g(G,0) :- elective(G), not gc(G,_).
lb_groups(B) :- fc(F), E = #sum{ N,G : need_g(G,N) }, B = F + E.
lb_total(B)  :- total_req(K), rec_cr(H), B = K - H.
rtk_cr(R) :- R = #sum{ Cr,C : rtk(C), credits(C,Cr) }.  % requested retakes: always planned
lb(B) :- rtk_cr(R), M = #max{ X : lb_groups(X) ; X : lb_total(X) ; 0 }, B = M + R.
ub(U) :- U = #sum{ Cr,C : plannable(C), credits(C,Cr) }.
s2_over(V) :- lb(B), ub(U), goal(s2,_), V = B+1..U,
              #sum{ Cr,C : planned(C), credits(C,Cr) } >= V.
#minimize{ 1@P,V : s2_over(V), goal(s2,P) }.

#defined hist/3. #defined enrolled/2. #defined offer_x/3. #defined pre/3. #defined co/3.
#defined need_before/2. #defined need_upto/2. #defined load_cap/2. #defined skip/1.
#defined allow_summer/1. #defined pin/2. #defined ban/2. #defined not_before/2.
#defined min_credits/2. #defined max_credits/2. #defined gcap/2.
#defined total_req/1. #defined compulsory/1. #defined elective/1. #defined goal/2.
#defined formal_min/2. #defined formal_max/2. #defined must_retake/1.
#defined declared/1. #defined major_min/1. #defined major_list/2.
#defined sem_min/2. #defined frozen/1. #defined afail/2.

#show take/2. #show attempt/3.
