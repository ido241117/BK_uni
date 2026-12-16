% ============================ planner.lp =============================
% The ASP planner: one encoding, four modes, chosen by the fact mode(M):
%   generate  the best plan under the goals (default)
%   check     the rule instances a given plan (draft/2) breaks
%   repair    the fewest student decisions to give up (with draft/2: the
%             fewest cells of a draft to change), then the best plan
%   explain   with driver.py: minimal sets of rule instances that no plan
%             can satisfy together
% Input vocabulary: Planner/asp/adapter.py (build_facts).
%
% Rules are families of instances: viol(F,K,X) says instance (F,K) is
% broken; on(F,K) says it is enforced.  generate: every violation is
% forbidden (no keys, no switches are grounded).  repair: hard families
% on, soft ones (the student's decisions) switchable.  explain: every
% family switchable.  check: nothing enforced, the broken instances are
% reported.  Switches are #external enf(F,K), created only in the modes
% that switch; key/2 and the draft helpers are grounded only in the modes
% that read them.
%
% Speed-ups and where they hold:
%  O1 cells pruned statically: generate by every rule; repair by the hard
%     rules only (offering, level by year, prerequisite chains); none in
%     check and explain, where any cell may be needed
%  O2 at most one term per course: every mode (one planned attempt per
%     course is the plan space, not a family)
%  O3 the record folded into constants: every mode
%  O4 goals as thresholds, the S2 lower bound LB: generate and repair
%     (graduation is hard in both; requested retakes count in LB only in
%     generate, since repair may give one up)
%  O5 interchangeable electives in name order: generate and repair (a
%     course in the draft is singled out)
%  O6 implied S1 bound from finite capacities: generate uses student hard
%     caps and statically closed terms; repair can use a student cap when on
% S1 participates after S11: the last used term is then the
% graduation term.
% =====================================================================

gen :- mode(generate).   rep :- mode(repair).
chk :- mode(check).      exp :- mode(explain).
opt  :- gen.   opt  :- rep.      % goals and the speed-ups O4, O5
full :- chk.   full :- exp.      % every cell, no pruning
nogen :- rep.  nogen :- full.

sem(1..horizon).
plan(S)   :- sem(S), hist_end(T), S > T.
course(C) :- credits(C,_).
offered(C,S) :- offer(C,S), not offer_x(C,S,false).
offered(C,S) :- offer_x(C,S,true).

% ---------- the record (constant, O3) -------------------------------------
rec(C) :- hist(C,_,G), g_pass(P), G >= P.                 % passed
rec(C) :- enrolled(C,_).                                  % pending = passed
open_c(C) :- course(C), not rec(C).                       % may be planned
rec_cr(H) :- H = #sum{ Cr,C : rec(C), credits(C,Cr) }.
rtk(C) :- must_retake(C), rec(C).    % requested retake of a passed course: never credited again
plannable(C) :- open_c(C).
plannable(C) :- rtk(C).
plannable(C) :- course(C), nogen.    % a passed course planned again breaks p4 (soft)
comp(C) :- compulsory(G), in_group(G,C).
% elective courses: prior(C) is passed or requested by the student (asked/1), new(C) is neither.
% A free choice (choice/1) must be planned, but counts as any other elective.
prior(C) :- course(C), not comp(C), rec(C).
prior(C) :- course(C), not comp(C), asked(C).
new(C)   :- course(C), not comp(C), not prior(C).

% ---------- cells (O1) ------------------------------------------------------
closed_summer(S) :- plan(S), type(S,summer), not allow_summer(S).
closed(S) :- closed_summer(S).
closed(S) :- plan(S), skip(S).
closed(S) :- plan(S), frozen(S).
% open_for(C,S): term S may hold course C (a frozen term only its pins, with summer registration)
open_for(C,S) :- gen, plannable(C), plan(S), not closed(S).
open_for(C,S) :- gen, plannable(C), pin(C,S), frozen(S), not skip(S), not closed_summer(S).
too_early(C,S) :- plannable(C), plan(S), not_before(C,J), S < J.
afail_early(C,S) :- plannable(C), plan(S), afail(C,F), S <= F.  % retaken after the failure
% slot0(C,S): a term an attempt of C may use; the assumed failure must lie in one too (below)
slot0(C,S) :- open_for(C,S), offered(C,S), not too_early(C,S).
cell0(C,S) :- slot0(C,S), not afail_early(C,S).
cell0(C,S) :- rep, plannable(C), plan(S), offered(C,S), not too_early(C,S).
% earliest term: every prerequisite clause has an option credited before S,
% every corequisite clause one credited by S (loads and milestones ignored,
% so this only removes impossible cells)
could_before(A,S) :- rec(A), plan(S), opt.
could_before(A,S) :- cell(A,S2), plan(S), S2 < S, opt.
could_by(A,S)     :- could_before(A,S).
could_by(A,S)     :- cell(A,S), opt.
need(C,pre(K))  :- pre(C,K,_).
need(C,co(K))   :- co(C,K,_).
met(C,pre(K),S) :- pre(C,K,A), could_before(A,S).
met(C,co(K),S)  :- co(C,K,A), could_by(A,S).
need_n(C,N) :- plannable(C), opt, N = #count{ R : need(C,R) }.
cell(C,S) :- cell0(C,S), need_n(C,N), N <= #count{ R : met(C,R,S) }.
cell(C,S) :- full, course(C), plan(S).

% ---------- variables (O2) --------------------------------------------------
{ take(C,S) : cell(C,S) } 1 :- plannable(C), not chk.
take(C,S) :- chk, draft(C,S), cell(C,S).
:- chk, draft(C,S), not cell(C,S).                 % a cell the plan space has no room for
:- chk, draft(C,S), draft(C,S2), S < S2.           % (the driver reports it as unrepresentable)
planned(C) :- take(C,_).
tries(C,K) :- planned(C), K = #count{ S : hist(C,S,_) ; S : enrolled(C,S) ; S : afail(C,S) }.
attempt(C,S,K+1) :- take(C,S), tries(C,K).
done(C) :- rec(C).
done(C) :- planned(C).
{ eta(C,G) : elective(G), in_group(G,C), not comp(C) } 1 :- done(C).

% credited by term S (O3: planned courses only; a retake of a passed course adds none)
by(C,S) :- take(C,S), open_c(C).
by(C,S) :- by(C,S-1), plan(S).

% ---------- attempts --------------------------------------------------------------
% att(C,S): C has an attempt in term S, planned (take) or the assumed failure (fixed: load, no
% credits). The rules on an attempt below range over att, so they bind both alike.
fixed(C,S) :- afail(C,S), plan(S).
% accumulated credits: only courses that count in a group (below) accumulate; idle(C) is done but
% counts in none. A new course is never idle in a valid plan, so generate only asks it of the others.
idle(C) :- prior(C), done(C), not counted(C).
idle(C) :- nogen, new(C), done(C), not counted(C).
acc(C,S) :- by(C,S), not idle(C).
idle_rec(C,Cr) :- idle(C), rec(C), credits(C,Cr).
att(C,S) :- take(C,S).
att(C,S) :- fixed(C,S).
:- gen, fixed(C,S), not slot0(C,S).       % generate: the cells hold the rules pruned into them

% ---------- temporal rules ----------------------------------------------------
pre_ok(C,K,S) :- pre(C,K,A), rec(A), att(C,S).
pre_ok(C,K,S) :- pre(C,K,A), by(A,S-1), att(C,S).
co_ok(C,K,S)  :- co(C,K,A), rec(A), att(C,S).
co_ok(C,K,S)  :- co(C,K,A), by(A,S), att(C,S).
viol(m3,(C,K),S) :- att(C,S), pre(C,K,_), not pre_ok(C,K,S).
viol(m4,(C,K),S) :- att(C,S), co(C,K,_),  not co_ok(C,K,S).
viol(m2,C,S) :- att(C,S), need_before(C,Q), rec_cr(H),
                #sum{ Cr,D : acc(D,S-1), credits(D,Cr) ; -Cr,D,r : idle_rec(D,Cr) } < Q - H.
own_rec(C,X) :- rec(C), credits(C,X).                    % C itself never counts for C
own_rec(C,0) :- open_c(C).
viol(m2,C,S) :- att(C,S), need_upto(C,Q), rec_cr(H), own_rec(C,X),
                #sum{ Cr,D : acc(D,S), D != C, credits(D,Cr) ; -Cr,D,r : idle_rec(D,Cr), D != C } < Q - H + X.
% rules generate prunes into the cells (O1)
viol(m1,C,S)   :- nogen, att(C,S), not offered(C,S).
viol(nb,C,S)   :- nogen, att(C,S), too_early(C,S).
viol(skip,S,0) :- nogen, att(C,S), skip(S).
viol(skip,S,0) :- nogen, att(C,S), type(S,summer), not allow_summer(S).
frozen_pin(C,S) :- pin(C,S), frozen(S).
viol(frz,S,0)  :- nogen, att(C,S), frozen(S), not pin(C,S).
viol(afl,C,S)  :- nogen, take(C,S), afail_early(C,S).
viol(p4,C,S)   :- nogen, take(C,S), rec(C), not rtk(C).
% student decisions
viol(pin,(C,S),0) :- pin(C,S), not att(C,S).    % a pin in the failure's term is that attempt
viol(rtk,C,0)     :- must_retake(C), not planned(C).

% ---------- loads ---------------------------------------------------------------
% fixed load: attempts that are not variables (an assumed failure, att above); load, no credits.
usable(S) :- open_for(_,S).
usable(S) :- nogen, plan(S).
usable(S) :- fixed(_,S).
% School reference loads are soft S11 deviations below, never rule violations.
% Only the student's explicit limits, load_cap and sem_min, are (switchable in repair) constraints.
viol(cap,S,0) :- usable(S), load_cap(S,M),
                 M < #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) }.
% a student's minimum for a term, in every term
viol(smin,S,0) :- sem_min(S,M), plan(S),
                  M > #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) }.
% late(S): some course is planned in S or later
late(S) :- take(_,S).
late(S) :- fixed(_,S).
late(S) :- late(S+1), plan(S).

% ---------- graduation requirements (the plan's end state) ----------------------
counted(C) :- comp(C), done(C).
counted(C) :- eta(C,_).
fmiss((comp,G))  :- compulsory(G), in_group(G,C), open_c(C), not planned(C).
fmiss((choice,C)) :- choice(C), not done(C).
fmiss((cr,G))    :- elective(G), min_credits(G,K), K > #sum{ Cr,C : eta(C,G), credits(C,Cr) }.
fmiss(total)     :- total_req(K), K > #sum{ Cr,C : counted(C), credits(C,Cr) }.
fmiss((major,H)) :- declared(H), major_min(K),
                    K > #sum{ Cr,C : major_list(H,C), done(C), credits(C,Cr) }.
viol(grad,R,0) :- fmiss(R).
req((comp,G)) :- compulsory(G).   req((cr,G)) :- min_credits(G,_).   req((choice,C)) :- choice(C).
req(total)  :- total_req(_).
req((major,H)) :- declared(H).
% which courses count (the plan space, not a family; Planner/asp/model/allocation.py, rules 1-4).
% An elective group has no credit maximum: a course beyond its need counts in another group that
% accepts it (guest/2) or in none.
% 1. no counted course is redundant: without it the group would miss its credits
has(G,X) :- eta(C,G), credits(C,X).
:- has(G,X), min_credits(G,K), K+X <= #sum{ Cr,C : eta(C,G), credits(C,Cr) }.
% 2. a new course always counts
viol(surplus,C,0) :- planned(C), new(C), not counted(C).
% 3. a new course does not count in G while a prior course of at least its credits could: one that
%    counts nowhere, or a member of G that counts in another group
has_new(G,X) :- eta(C,G), new(C), credits(C,X).
:- idle(C), prior(C), elective(G), in_group(G,C), credits(C,X), has_new(G,Y), Y <= X.
:- prior(C), eta(C,H), elective(G), in_group(G,C), not guest(G,C), G != H, credits(C,X), has_new(G,Y), Y <= X.
% 4. the units of the free slot (slots/1) fill any gap exactly: no new course overshoots
:- slots(G), has_new(G,_), min_credits(G,K), K < #sum{ Cr,C : eta(C,G), credits(C,Cr) }.
% implied capacity bound when rules may be off (F2; sound whatever is switched): if the total
% requirement is enforced, the planned credits fit in the terms, a term holding at most its
% student cap when that cap is enforced and at most every plannable credit otherwise.
ub_all(U) :- nogen, U = #sum{ Cr,C : plannable(C), credits(C,Cr) }.
:- nogen, on(grad,total), total_req(K), rec_cr(H), ub_all(U),
   #sum{ M,S : load_cap(S,M), on(cap,S) ;
         U,S : plan(S), not on(cap,S) } < K - H.

% ---------- graduation term by term (P2: nothing after it; not in generate,
% where the S1 thresholds imply it) --------------------------------------------
gsem(S) :- nogen, sem(S), hist_end(T), S >= T.
cr_by(C,S) :- rec(C), gsem(S).
cr_by(C,S) :- by(C,S), gsem(S).
miss((comp,G),S) :- compulsory(G), in_group(G,C), gsem(S), not cr_by(C,S).
miss((choice,C),S) :- choice(C), gsem(S), not cr_by(C,S).
miss((cr,G),S)   :- elective(G), min_credits(G,K), gsem(S),
                    K > #sum{ Cr,C : eta(C,G), cr_by(C,S), credits(C,Cr) }.
miss(total,S)    :- total_req(K), gsem(S),
                    K > #sum{ Cr,C : counted(C), cr_by(C,S), credits(C,Cr) }.
miss((major,H),S):- declared(H), major_min(K), gsem(S),
                    K > #sum{ Cr,C : major_list(H,C), cr_by(C,S), credits(C,Cr) }.
reached(S) :- gsem(S), not miss(_,S).
grad(S)    :- reached(S), not reached(S-1).
% a requested retake may come after the requirements are met: the plan then ends with it
% (so does an unused course the student requested)
fin(T)     :- grad(G), T = #max{ X : X = G ; S : take(C,S), must_retake(C) ; S : take(C,S), idle(C), prior(C) }.
last(T)    :- fin(T).
last(horizon) :- nogen, not grad(_).
viol(p2,C,S) :- take(C,S), last(T), S > T.

% ---------- drafts (repair) -------------------------------------------------------
has_draft :- draft(_,_).
fix1(C,S) :- rep, has_draft, pin(C,S).                                  % cells another student
fix0(C,S) :- rep, has_draft, course(C), plan(S), skip(S).                % decision already fixes
fix0(C,S) :- rep, has_draft, course(C), plan(S), type(S,summer), not allow_summer(S).
fix0(C,S) :- rep, has_draft, course(C), plan(S), frozen(S), not pin(C,S).
fix0(C,S) :- rep, has_draft, course(C), plan(S), rec(C), not rtk(C).
dup(C,S)  :- draft(C,S), fix1(C,S).                      % same value: one family only
dup(C,S)  :- fix0(C,S), not draft(C,S).
dcell(C,S) :- rep, has_draft, course(C), plan(S), not dup(C,S).
viol(draft,(C,S),0) :- dcell(C,S), draft(C,S), not take(C,S).
viol(draft,(C,S),0) :- dcell(C,S), take(C,S), not draft(C,S).
diff(C,S) :- rep, draft(C,S), plan(S), not take(C,S).     % changed cells (report)
diff(C,S) :- rep, has_draft, take(C,S), not draft(C,S).

% ---------- families and switches ---------------------------------------------------
% F3: a key only where some plan can break the instance (the others add switches, never answers)
key(m1,C) :- nogen, course(C), plan(S), not offered(C,S).     % not offered in some term
key(nb,C) :- nogen, not_before(C,J), plan(S), S < J.          % some term is too early
% the part of the record that always counts does not already meet it
rec_sure(H) :- nogen, H = #sum{ Cr,C : rec(C), comp(C), credits(C,Cr) }.
key(m2,C) :- nogen, need_before(C,Q), rec_sure(H), Q > H.
key(m2,C) :- nogen, need_upto(C,Q), rec_sure(H), own_rec(C,X), Q - H + X > 0.
pre_rec(C,K) :- pre(C,K,A), rec(A).     co_rec(C,K) :- co(C,K,A), rec(A).     % clause met by the record
key(m3,(C,K)) :- nogen, pre(C,K,A), not pre_rec(C,K).
key(m4,(C,K)) :- nogen, co(C,K,A), not co_rec(C,K).
key(cap,S) :- nogen, load_cap(S,M).      key(smin,S) :- nogen, sem_min(S,M).
key(skip,S) :- nogen, skip(S).          key(skip,S) :- nogen, plan(S), type(S,summer), not allow_summer(S).
key(frz,S) :- nogen, frozen(S).         key(afl,C) :- nogen, afail(C,F).
key(p4,C) :- nogen, rec(C), not rtk(C). key(p2,C) :- nogen, course(C).
key(surplus,C) :- nogen, new(C).               % a compulsory course counts, a prior one need not
key(pin,(C,S)) :- nogen, pin(C,S).      key(rtk,C) :- nogen, must_retake(C).   key(grad,R) :- nogen, req(R).
key(draft,(C,S)) :- nogen, dcell(C,S).
soft(pin;skip;cap;smin;frz;afl;rtk;p4;draft).                 % the student's decisions
:- viol(F,K,X), gen.          % named variables: '_' would add helper rules
on(F,K) :- rep, key(F,K), not soft(F).
#external enf(F,K) : key(F,K), soft(F), rep.
#external enf(F,K) : key(F,K), exp.
on(F,K) :- enf(F,K).
:- viol(F,K,X), on(F,K).
relaxed(F,K) :- nogen, viol(F,K,X), soft(F).

% ---------- O5 interchangeable electives ----------------------------------------------
related(C) :- pre(C,_,_).  related(C) :- co(C,_,_).
related(A) :- pre(_,_,A).  related(A) :- co(_,_,A).
related(C) :- need_before(C,_).  related(C) :- need_upto(C,_).
related(C) :- pin(C,_).  related(C) :- offer_x(C,_,_).  related(C) :- hist(C,_,_).
related(C) :- afail(C,_).  related(C) :- draft(C,_).  related(C) :- asked(C).
% a course an active goal singles out is not interchangeable
related(C) :- wanted(C), goal(s4,_).   related(C) :- rcm(C,_), goal(s6,_).   related(A) :- rcm(_,A), goal(s6,_).
related(C) :- prev(C,_), goal(r1,_).   related(C) :- oh(C,_), goal(oh,_).
symc(C) :- opt, open_c(C), elective(G), in_group(G,C), not comp(C), not related(C).
differ(A,B) :- symc(A), symc(B), A != B, credits(A,X), credits(B,Y), X != Y.
differ(A,B) :- symc(A), symc(B), A != B, in_group(G,A), not in_group(G,B).
differ(A,B) :- symc(A), symc(B), A != B, in_group(G,B), not in_group(G,A).
differ(A,B) :- symc(A), symc(B), A != B, major_list(H,A), not major_list(H,B).
differ(A,B) :- symc(A), symc(B), A != B, major_list(H,B), not major_list(H,A).
differ(A,B) :- symc(A), symc(B), A != B, cell(A,S), not cell(B,S).
differ(A,B) :- symc(A), symc(B), A != B, cell(B,S), not cell(A,S).
differ(A,B) :- symc(A), symc(B), A != B, goal(lo,_), low_c(A), not low_c(B).       % LO
differ(A,B) :- symc(A), symc(B), A != B, goal(lo,_), low_c(B), not low_c(A).
same(A,B) :- symc(A), symc(B), A < B, not differ(A,B).
next(A,B) :- same(A,B), not between(A,B).
between(A,B) :- same(A,X), same(X,B).
take_by(A,S) :- symc(A), take(A,S).
take_by(A,S) :- take_by(A,S-1), plan(S), symc(A).
:- next(A,B), take(B,S), not take_by(A,S).

% ---------- the free-elective slot ----------------------------------------------------
% Its credits are 1-credit units in one term: a unit needs the unit before it in the same term.
:- gen, next_unit(A,B), take(B,S), not take(A,S).

% ---------- goals (generate and repair; O4) --------------------------------------------
% S1: the number of late terms is the graduation term minus the record's last term.
#minimize{ 1@P,S : late(S), goal(s1,P), opt }.
% O6 implied S1 bound (true in every valid plan): if the load caps of the terms up to T
% sum to less than LB, some course comes after T.
ocap(S,M) :- gen, usable(S), load_cap(S,M0), M = #min{ M0 ; Y : closed_cr(S,Y) }.
ocap(S,M) :- gen, usable(S), closed_cr(S,M), not load_cap(S,_).
% a closed term holds only the courses open for it (a frozen term its pins) and its fixed
% attempts: at most their credits (F1)
closed_cr(S,Y) :- gen, usable(S), closed(S),
                  Y = #sum{ Cr,C : cell(C,S), credits(C,Cr) ; Cr,f,C : fixed(C,S), credits(C,Cr) }.
ocap(S,M) :- rep, usable(S), load_cap(S,M), on(cap,S).
uncapped(S) :- opt, usable(S), not ocap(S,_).
uncapped_upto(T) :- uncapped(S), plan(T), S <= T.
cap_upto(T,K) :- opt, plan(T), not uncapped_upto(T), K = #sum{ M,S : ocap(S,M), S <= T }.
late(T+1) :- cap_upto(T,K), lb(B), K < B, plan(T+1).

% S11: one goal for both sides of the school reference. Deficits remain restricted to
% regular terms before the last; excess above the regular/summer maximum counts in every term.
% Fixed failed attempts are included in both directions. Plans within school bounds keep cost 0.
short(S,V) :- opt, plan(S), type(S,Ty), formal_min(Ty,M), V = 1..M, late(S+1),
              #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) } <= M - V.
fixed_cr(S,F) :- opt, plan(S), F = #sum{ Cr,C : fixed(C,S), credits(C,Cr) }.
search_max(S,M) :- opt, usable(S), ub(U), fixed_cr(S,F), M = #min{ U+F ; X : load_cap(S,X) }.
excess(S,V) :- opt, plan(S), type(S,Ty), formal_max(Ty,M), search_max(S,D), V = 1..D,
               #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) } >= M + V.
#minimize{ 1@P,S,V : short(S,V), goal(s11,P) }.
#minimize{ 1@P,S,V : excess(S,V), goal(s11,P) }.

% S2: planned credits above the lower bound LB.
fc(F) :- opt, F = #sum{ Cr,C : comp(C), open_c(C), credits(C,Cr) }.
free_in(G,C) :- elective(G), in_group(G,C), rec(C).        % count for G
free_in(G,C) :- elective(G), in_group(G,C), comp(C).       % without cost
gc(G,X) :- opt, elective(G), in_group(G,C), open_c(C), not comp(C), credits(C,X).
cmin(G,X) :- gc(G,_), X = #min{ Y : gc(G,Y) }.
uni(G) :- gc(G,_), #count{ Y : gc(G,Y) } = 1.
free_cr(G,H) :- opt, elective(G), H = #sum{ Cr,C : free_in(G,C), credits(C,Cr) }.
rc(G,R) :- free_cr(G,H), R = #max{ 0 ; L - H : min_credits(G,L) }.
rq(G,M) :- rc(G,R), uni(G), cmin(G,X), M = (R + X - 1) / X.
need_g(G,N) :- rq(G,M), cmin(G,X), N = X * M.
need_g(G,R) :- rc(G,R), gc(G,_), not uni(G).
need_g(G,0) :- opt, elective(G), not gc(G,_).
% the student's free choices are always planned: one that can count in G only adds its credits to G's
% part of the bound, also beyond what G needs
choice_cr(G,F) :- opt, elective(G), F = #sum{ Cr,C : only_in(C,G), credits(C,Cr) }.
only_in(C,G) :- opt, choice(C), open_c(C), elective(G), in_group(G,C), #count{ H : elective(H), in_group(H,C) } = 1.
part(G,N) :- choice_cr(G,F), N = #max{ F ; M : need_g(G,M) }.
lb_groups(B) :- fc(F), E = #sum{ N,G : part(G,N) }, B = F + E.
lb_total(B)  :- opt, total_req(K), rec_cr(H), B = K - H.
rtk_cr(R) :- gen, R = #sum{ Cr,C : rtk(C), credits(C,Cr) }.  % requested retakes: always planned
rtk_cr(0) :- rep.                                             % (repair may give one up)
lb(B) :- rtk_cr(R), M = #max{ X : lb_groups(X) ; X : lb_total(X) ; 0 }, B = M + R.
ub(U) :- opt, U = #sum{ Cr,C : plannable(C), credits(C,Cr) }.
s2_over(V) :- lb(B), ub(U), goal(s2,_), V = B+1..U,
              #sum{ Cr,C : planned(C), credits(C,Cr) } >= V.
#minimize{ 1@P,V : s2_over(V), goal(s2,P) }.

% ---------- the other goals ------------------------------------------------
% A term's load as thresholds: ge(S,V) iff its load (fixed attempts included) is at least V. Shared
% by the load goals S5, S8, ST; no load value is ever materialized. search_max is only a finite
% mathematical domain (all plannable credits plus fixed load, tightened by a student cap).
ldg :- goal(s5,_).  ldg :- goal(s8,_).  ldg :- goal(st,_).
ge(S,V) :- ldg, opt, search_max(S,M), V = 1..M,
           #sum{ Cr,C,t : take(C,S), credits(C,Cr) ; Cr,C,f : fixed(C,S), credits(C,Cr) } >= V.

% S5 balanced load: the heaviest term, as the number of thresholds some term reaches.
heavy(V) :- ge(S,V), goal(s5,_).
#minimize{ 1@P,V : heavy(V), goal(s5,P) }.

% S8 regular terms in the preferred band: credits above it, and below it in every term before
% the last used one.
s8(S,o,X-H) :- band(_,H), goal(s8,_), type(S,regular), ge(S,X), X > H.
s8(S,u,V)   :- band(L,_), goal(s8,_), type(S,regular), plan(S), late(S+1), V = 1..L, not ge(S,L-V+1).
#minimize{ 1@P,S,K,V : s8(S,K,V), goal(s8,P) }.
% implied (generate): the LB planned credits sit in the terms up to the last used one; a regular
% term holds at most H plus its credits above the band, another term at most its capacity
:- gen, goal(s8,_), band(_,H), lb(B),
   #sum{ 1,S,X : ge(S,X), X > H, type(S,regular) ; H,S,h : late(S), plan(S), type(S,regular) ;
         M,S,c : late(S), plan(S), not type(S,regular), ocap(S,M) } < B.

% ST credit targets: |load - target| in each term with a target.
st(S,o,X-W) :- target(S,W), goal(st,_), ge(S,X), X > W.
st(S,u,V)   :- target(S,W), goal(st,_), V = 1..W, not ge(S,W-V+1).
#minimize{ 1@P,S,K,V : st(S,K,V), goal(st,P) }.

% S7 a summer with non-internship study is in its band.
sge(S,V) :- goal(s7,_), opt, plan(S), type(S,summer), search_max(S,M), V = 1..M,
            #sum{ Cr,C : take(C,S), credits(C,Cr), not internship(C) } >= V.
s7(S,o,X-H) :- sband(_,H), sge(S,X), X > H.
s7(S,u,V)   :- sband(L,_), sge(S,1), V = 1..L, not sge(S,L-V+1).
#minimize{ 1@P,S,K,V : s7(S,K,V), goal(s7,P) }.

% S10 summer credits exclude internships.
#minimize{ Cr@P,C,S : take(C,S), plan(S), type(S,summer), credits(C,Cr), not internship(C), goal(s10,P) }.

% S4 wanted courses neither passed nor planned.
#minimize{ 1@P,C : wanted(C), not done(C), goal(s4,P) }.

% S6 recommended order: C planned while its recommended course A is neither passed nor planned
% in an earlier term.
kn(C,A) :- opt, goal(s6,_), take(C,S), rcm(C,A), not rec(A), not by(A,S-1).
#minimize{ 1@P,C,A : kn(C,A), goal(s6,P) }.

% R1 plan revision: previous (course, term) pairs the plan does not keep.
#minimize{ 1@P,C,S : prev(C,S), not take(C,S), goal(r1,P) }.

% OH offering history: placements in a term part where the course has not run (adapter: oh/2).
#minimize{ 1@P,C,S : take(C,S), oh(C,S), goal(oh,P) }.

% ---------- goals only this solver has --------------------------------------
% RT retakes: a compulsory failed course or a requested retake as early as possible; no retake of
% a failed course that is neither.
failed_c(C) :- hist(C,_,0), not rec(C).
must_rt(C)  :- failed_c(C), comp(C).
must_rt(C)  :- must_retake(C).
#minimize{ S@P,C,r : take(C,S), must_rt(C), goal(rt,P) }.
#minimize{ 1@P,C,v : take(C,S), failed_c(C), not must_rt(C), goal(rt,P) }.

% LO lower-level (1xxx, 2xxx) courses in earlier terms: the sum of their term indices.
#minimize{ S@P,C,l : take(C,S), low_c(C), goal(lo,P) }.

% FEE tuition: a term with load in a tier's range [Lo,Hi] costs Base + Rate per credit above
% Over (adapter: fee_tier(Type,K,Lo,Hi,Base,Rate,Over), Lo >= 1; an empty term costs nothing).
ldg :- goal(fee,_).
in_tier(S,K) :- goal(fee,_), plan(S), type(S,Ty), fee_tier(Ty,K,Lo,Hi,_,_,_), ge(S,Lo), not ge(S,Hi+1).
#minimize{ B@P,S,b : in_tier(S,K), type(S,Ty), fee_tier(Ty,K,_,_,B,_,_), goal(fee,P) }.
#minimize{ R@P,S,X,r : in_tier(S,K), type(S,Ty), fee_tier(Ty,K,_,_,_,R,O), ge(S,X), X > O, goal(fee,P) }.

% ---------- mode objectives ---------------------------------------------------------------
#minimize{ 1@20,F,K : viol(F,K,X), soft(F), rep }.   % repair: decisions given up
#minimize{ 1@21,F,K : viol(F,K,X), chk }.            % check: the counting that breaks fewest
#maximize{ 1@20,C : counted(C), chk }.               % instances, then the one with most courses

#defined hist/3. #defined enrolled/2. #defined offer_x/3. #defined pre/3. #defined co/3.
#defined need_before/2. #defined need_upto/2. #defined load_cap/2. #defined skip/1.
#defined allow_summer/1. #defined pin/2. #defined not_before/2.
#defined min_credits/2. #defined guest/2. #defined slots/1.
#defined asked/1. #defined choice/1.
#defined total_req/1. #defined compulsory/1. #defined elective/1. #defined goal/2.
#defined formal_min/2. #defined must_retake/1.
#defined declared/1. #defined major_min/1. #defined major_list/2.
#defined sem_min/2. #defined frozen/1. #defined afail/2.
#defined draft/2. #defined mode/1.
#defined formal_max/2. #defined band/2. #defined sband/2. #defined target/2.
#defined wanted/1. #defined rcm/2. #defined prev/2. #defined oh/2.
#defined next_unit/2. #defined low_c/1. #defined fee_tier/7.

#show take/2. #show attempt/3. #show viol/3. #show relaxed/2. #show diff/2. #show eta/2.
