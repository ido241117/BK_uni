% ============================ engine.lp ============================
% Reading of the CSP of Section 3. Nothing here names a course or a group.

% ---------- index sets ------------------------------------------------
sem(1..horizon).
plan(S)   :- sem(S), hist_end(T), S > T.
course(C) :- credits(C,_).
offered(C,S) :- offer(C,S), not offer_x(C,S,false).          % Offer (+) Offer_x
offered(C,S) :- offer_x(C,S,true).

% ---------- variables -------------------------------------------------
take(C,S) :- hist(C,S,_).                                    % record (constants)
take(C,S) :- enrolled(C,S).
{ take(C,S) } :- course(C), plan(S).                         % x_{m,i}
comp(C) :- compulsory(G), in_group(G,C).
{ eta(C,G) : elective(G), in_group(G,C), not comp(C) } 1 :- done(C).      % y_{m,H}

% ---------- derived Booleans and sums ---------------------------------
pass(C,S)     :- hist(C,S,G), g_pass(P), G >= P.             % status pass
pass(C,S)     :- enrolled(C,S).                              % status pending
pass(C,S)     :- take(C,S), plan(S).                         % pending (planned)
pass_by(C,S)  :- pass(C,S).
pass_by(C,S)  :- pass_by(C,S-1), sem(S).                     % m in S_{<=i}
tried_by(C,S) :- take(C,S).
tried_by(C,S) :- tried_by(C,S-1), sem(S).                    % m in A_{<=i}
done(C)       :- pass_by(C,horizon).                         % m in S
passed_rec(C) :- hist(C,S,G), g_pass(P), G >= P.
passed_rec(C) :- enrolled(C,_).
counted(C)    :- compulsory(G), in_group(G,C), done(C).      % m counts toward a group
counted(C)    :- eta(C,_).

load(S,L)   :- sem(S), L = #sum{ Cr,C : take(C,S), credits(C,Cr) }.
earned(S,E) :- sem(S), E = #sum{ Cr,C : pass_by(C,S-1), credits(C,Cr) }.
fee_of(S,F) :- plan(S), load(S,L), type(S,Ty), fee(Ty,L,F).

% ---------- temporal constraints (one violation atom per instance) -----
viol(m1,C,S) :- take(C,S), plan(S), not offered(C,S).
pre_ok(C,K,S) :- pre(C,K,A), pass_by(A,S-1), sem(S).
co_ok(C,K,S)  :- co(C,K,A),  pass_by(A,S),   sem(S).
pri_ok(C,K,S) :- pri(C,K,A), tried_by(A,S-1), sem(S).
viol(m3,(C,K),S) :- take(C,S), plan(S), pre(C,K,_), not pre_ok(C,K,S).
viol(m4,(C,K),S) :- take(C,S), plan(S), co(C,K,_),  not co_ok(C,K,S).
viol(m5,(C,K),S) :- take(C,S), plan(S), pri(C,K,_), not pri_ok(C,K,S).
viol(m2,C,S) :- take(C,S), plan(S), need_before(C,Q), earned(S,E), E < Q.      % first form
viol(m2,C,S) :- take(C,S), plan(S), need_upto(C,Q),                            % second form
                Q > #sum{ Cr,D : pass_by(D,S), credits(D,Cr), D != C }.
viol(nb,C,S)  :- take(C,S), plan(S), not_before(C,J), S < J.          % level by cohort year

% ---------- exogenous and student constraints -------------------------
viol(capx,S,L) :- plan(S), load(S,L), load_cap_x(S,Q), L > Q.        % exogenous
viol(cap,S,L)  :- plan(S), load(S,L), load_cap(S,Q), L > Q.          % personal
viol(skip,S,L) :- plan(S), load(S,L), L > 0, skip(S).
viol(skip,S,L) :- plan(S), load(S,L), L > 0, type(S,summer), not allow_summer(S).
viol(pin,(C,S),0) :- pin(C,S), not take(C,S).
viol(ban,(C,S),0) :- ban(C,S), take(C,S).
viol(rtk,C,0)  :- must_retake(C), #count{ S : take(C,S), plan(S) } = 0.
viol(fee,total,F) :- budget_total(B), F = #sum{ X,S : fee_of(S,X) }, F > B.

% ---------- planning restrictions P1, P2, P4 --------------------------
viol(p1,C,S) :- take(C,S), take(C,S2), plan(S), plan(S2), S2 < S.
viol(p2,C,S) :- take(C,S), plan(S), last(T), S > T.
viol(p4,C,S) :- take(C,S), plan(S), passed_rec(C), not imp(C), not must_retake(C).

% ---------- global constraints, evaluated by semester i ---------------
% miss(R,S): graduation requirement R is not yet met with S_{<=S} in place of S.
miss((comp,G),S) :- compulsory(G), in_group(G,C), sem(S), not pass_by(C,S).
miss((cr,G),S)   :- elective(G), min_credits(G,K), sem(S),
                    K > #sum{ Cr,C : eta(C,G), pass_by(C,S), credits(C,Cr) }.
miss(total,S)    :- total_req(K), sem(S),
                    K > #sum{ Cr,C : counted(C), pass_by(C,S), credits(C,Cr) }.
miss((major,G),S):- declared(G), major_min(K), sem(S),
                    K > #sum{ Cr,C : major_list(G,C), pass_by(C,S), credits(C,Cr) }.
miss((ext,N),S)  :- ext_req(N), not ext_true(N), sem(S).
req(R) :- miss(R,_).
req((comp,G)) :- compulsory(G).  req((cr,G)) :- min_credits(G,_).
req(total) :- total_req(_).
req((major,G)):- declared(G).    req((ext,N)) :- ext_req(N).

reached(S) :- sem(S), not miss(_,S).
grad(S)    :- reached(S), not reached(S-1).                  % graduation semester T
% A requested retake may come after the requirements are met (even before
% the plan starts): the plan then ends with it.  fin(T) = grad(T) otherwise.
fin(T)     :- grad(G), T = #max{ X : X = G ; S : take(C,S), plan(S), must_retake(C) }.
last(T)    :- fin(T).
last(horizon) :- not grad(_).
viol(grad,R,horizon) :- miss(R,horizon).

% upper bounds and single counting (constraints on y only)
:- elective(G), max_credits(G,K), K < #sum{ Cr,C : eta(C,G), credits(C,Cr) }.
% a capped group may not be exceeded: its passed and planned credits stay within the cap
:- gcap(G,K), K < #sum{ Cr,C : in_group(G,C), passed_rec(C), credits(C,Cr) ;
                        Cr,C : in_group(G,C), take(C,S), plan(S), credits(C,Cr) }.
viol(surplus,C,S) :- take(C,S), plan(S), not counted(C),     % no surplus courses
                     not must_retake(C).                     % (a requested retake is not one)

% ---------- implied constraints (speed only; change no optimum) --------
% Implied credit bound: the plan carries at least the total minimum minus the
% credits already passed or pending in the record (old: plan_lb).  Only in
% generate mode, where the graduation families are enforced (not in check,
% repair or explain, where families may be off: it is no family itself).
hist_cr(H)  :- H = #sum{ Cr,C : passed_rec(C), credits(C,Cr) }.
plan_lb(K-H) :- total_req(K), hist_cr(H).
:- plan_lb(B), B > 0, not mode(check), not mode(repair), not mode(explain),
   B > #sum{ Cr,C,S : take(C,S), plan(S), credits(C,Cr) }.
% Interchangeable electives (elective_class(C,K,Rank)): for courses the student
% has not singled out, keep only the plan that uses lower-ranked members first,
% in non-decreasing term order (old: extension.lp section 17).
singled(C) :- pin(C,_).  singled(C) :- ban(C,_).  singled(C) :- hist(C,_,_).
singled(C) :- enrolled(C,_).  singled(C) :- offer_x(C,_,_).  singled(C) :- must_retake(C).
sym_free(C) :- elective_class(C,_,_), not singled(C).
take_by(C,S) :- sym_free(C), take(C,S2), plan(S2), sem(S), S >= S2.
:- elective_class(A,K,RA), elective_class(B,K,RB), RA < RB, sym_free(A), sym_free(B),
   take(B,S), plan(S), not take_by(A,S), not mode(check), not mode(repair),
   not mode(explain).  % families switched per course break the symmetry

% ---------- constraint families: one switch per family instance -------
key(m1,C) :- course(C).   key(p1,C) :- course(C).   key(p2,C) :- course(C).
key(p4,C) :- course(C).   key(surplus,C) :- course(C).
key(nb,C) :- not_before(C,_).
key(m2,C) :- need_before(C,_).  key(m2,C) :- need_upto(C,_).
key(m3,(C,K)) :- pre(C,K,_).   key(m4,(C,K)) :- co(C,K,_).   key(m5,(C,K)) :- pri(C,K,_).
key(capx,S) :- plan(S).  key(cap,S) :- plan(S).  key(skip,S) :- plan(S).
key(fee,total) :- budget_total(_).
key(pin,(C,S)) :- pin(C,S).  key(ban,(C,S)) :- ban(C,S).  key(rtk,C) :- must_retake(C).
key(grad,R) :- req(R).
soft(pin;ban;skip;cap;fee;rtk;p4;draft).                      % student decisions
hard(F) :- key(F,_), not soft(F).
#external enf(F,K) : key(F,K).
:- viol(F,K,_), enf(F,K).

% ---------- modes -----------------------------------------------------
:- mode(check), draft(C,S), plan(S), not take(C,S).
:- mode(check), take(C,S), plan(S), not draft(C,S).
has_draft :- draft(_,_).
fix1(C,S) :- pin(C,S).                                    % cells another student
fix0(C,S) :- ban(C,S).                                    % decision already fixes
fix0(C,S) :- course(C), plan(S), skip(S).
fix0(C,S) :- course(C), plan(S), type(S,summer), not allow_summer(S).
fix0(C,S) :- course(C), plan(S), passed_rec(C), not imp(C), not must_retake(C).
dup(C,S)  :- draft(C,S), fix1(C,S).                       % same value: one family only
dup(C,S)  :- course(C), plan(S), not draft(C,S), fix0(C,S).
cell(C,S) :- mode(repair), has_draft, course(C), plan(S), not dup(C,S).
viol(draft,(C,S),0) :- cell(C,S), draft(C,S), not take(C,S).
viol(draft,(C,S),0) :- cell(C,S), take(C,S), not draft(C,S).
key(draft,(C,S))    :- cell(C,S).
diff(C,S) :- mode(repair), draft(C,S), plan(S), not take(C,S).   % changed cells (report)
diff(C,S) :- mode(repair), has_draft, take(C,S), plan(S), not draft(C,S).

% ---------- projected GPA (P3) ----------------------------------------
exp_grade(C,G) :- expected(C,G).
exp_grade(C,G) :- course(C), default_expected(G), not expected(C,_).
attempt(C,S,G) :- hist(C,S,G).
attempt(C,S,G) :- enrolled(C,S), exp_grade(C,G).
attempt(C,S,G) :- take(C,S), plan(S), exp_grade(C,G).
beaten(C,G) :- attempt(C,_,G), attempt(C,_,G2), G2 > G.
later(C,S)  :- attempt(C,S,_), attempt(C,S2,_), S2 > S.
cnt_grade(C,G) :- retake_policy(best), attempt(C,_,G), not beaten(C,G).
cnt_grade(C,G) :- retake_policy(last), attempt(C,S,G), not later(C,S).
pts(C,P)     :- cnt_grade(C,G), band(Lo,Hi,P), Lo <= G, G <= Hi.
gpa_pts(X)   :- X = #sum{ Cr*P,C : pts(C,P), credits(C,Cr) }.
gpa_cr(N)    :- N = #sum{ Cr,C : pts(C,_), credits(C,Cr) }.
gpa_gap(D)   :- gpa_pts(X), gpa_cr(N), theta(Th), gp_scale(K), D = Th*N - K*X.
gpa_short(Y) :- gpa_gap(D), Y = (D + |D|) / 2.

% ---------- objectives (lexicographic) --------------------------------
retake(C,S)  :- take(C,S), plan(S), take(C,S2), S2 < S.
underload(S) :- plan(S), type(S,regular), load(S,L), L > 0,
                load_pref_min(M), L < M, last(T), S < T.
order_viol(A,B) :- rec_before(A,B), take(B,S), plan(S), not pass_by(A,S-1).
deficit(S,M-L) :- plan(S), type(S,Ty), formal_min(Ty,M), load(S,L), L < M,
                  last(T), S < T.                                    % S11 under reference
excess(S,L-M)  :- plan(S), type(S,Ty), formal_max(Ty,M), load(S,L), L > M. % S11 over reference

#minimize{ 1@8,F,K : viol(F,K,_), mode(check) }.
#minimize{ 1@7,R   : viol(grad,R,_) }.
#minimize{ 1@9,F,K : viol(F,K,_), soft(F), mode(repair) }.  % repair: decisions given up
% Goals switched on per request by goal(Id,P), P = priority (old optimize.lp);
% P must stay below 7.  Ids s1, s2, s11 are the planner's goals; the others
% are this engine's own.
#minimize{ T@P     : fin(T), goal(s1,P) }.                           % S1
#minimize{ Cr@P,C,S : take(C,S), plan(S), credits(C,Cr), goal(s2,P) }. % S2
#minimize{ D@P,S   : deficit(S,D), goal(s11,P) ; D@P,S : excess(S,D), goal(s11,P) }. % S11
#minimize{ X@P     : gpa_short(X), goal(gpa,P) }.
#minimize{ 1@P,C,S : retake(C,S), goal(rtk,P) }.
#minimize{ 1@P,S   : underload(S), goal(ul,P) ; 1@P,A,B : order_viol(A,B), goal(ord,P) }.
#minimize{ F@P,S   : fee_of(S,F), goal(fee,P) }.

#defined hist/3. #defined enrolled/2. #defined offer_x/3. #defined pre/3.
#defined co/3. #defined pri/3. #defined need_before/2. #defined need_upto/2.
#defined load_cap/2. #defined load_cap_x/2. #defined skip/1. #defined allow_summer/1.
#defined pin/2. #defined ban/2. #defined must_retake/1. #defined imp/1.
#defined budget_total/1. #defined min_credits/2.
#defined max_credits/2. #defined gcap/2.
#defined total_req/1. #defined declared/1. #defined major_list/2. #defined major_min/1.
#defined ext_req/1. #defined ext_true/1. #defined mode/1. #defined draft/2.
#defined expected/2. #defined rec_before/2. #defined compulsory/1. #defined elective/1.
#defined goal/2. #defined not_before/2. #defined formal_min/2. #defined formal_max/2. #defined elective_class/3.
#defined load_pref_min/1. #defined total_req/1.

% attempt(C,S,N): the plan takes C in term S as its N-th attempt (N > 1 is a retake).
attempt(C,S,N) :- take(C,S), plan(S), N = #count{ S2 : take(C,S2), S2 <= S }.
#show attempt/3. #show take/2. #show load/2. #show fee_of/2. #show grad/1. #show eta/2.
#show viol/3. #show diff/2. #show relaxed/2.
relaxed(F,K) :- viol(F,K,_), soft(F). #show gpa_short/1.
