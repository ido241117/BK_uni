% =====================================================================
% allocation.lp : which electives count (planner/model/allocation.py, rules 1-4), shared by
% engine.lp and optimized.lp. The same rules are in planner/solvers/asp/asp/planner.lp.
% =====================================================================
% prior(C): an elective passed or requested by the student; new(C): neither.
recorded(C) :- hist(C,_,G), g_pass(P), G >= P.
recorded(C) :- enrolled(C,_).
prior(C) :- course(C), not comp(C), recorded(C).
prior(C) :- course(C), not comp(C), asked(C).
new(C)   :- course(C), not comp(C), not prior(C).
% idle(C): done but counted in no group: it accumulates no credits.
idle(C) :- prior(C), done(C), not counted(C).
idle(C) :- new(C), done(C), not counted(C).
idle_rec(C,Cr) :- idle(C), recorded(C), credits(C,Cr).
% a free choice of the student must be planned
:- choice(C), not done(C).
% 1. no counted course is redundant
has(G,X) :- eta(C,G), credits(C,X).
:- has(G,X), min_credits(G,K), K+X <= #sum{ Cr,C : eta(C,G), credits(C,Cr) }.
% 2. a new course always counts: the surplus rule of each version
% 3. a new course does not take the place a prior one could have
has_new(G,X) :- eta(C,G), new(C), credits(C,X).
:- idle(C), prior(C), elective(G), in_group(G,C), credits(C,X), has_new(G,Y), Y <= X.
:- prior(C), eta(C,H), elective(G), in_group(G,C), not guest(G,C), G != H, credits(C,X), has_new(G,Y), Y <= X.
% 4. slots fill any gap exactly, with one remainder slot at most
:- slots(G), has_new(G,_), min_credits(G,K), K < #sum{ Cr,C : eta(C,G), credits(C,Cr) }.
:- slots(G), 2 <= #count{ C : eta(C,G), small_slot(C) }.

#defined asked/1. #defined choice/1. #defined guest/2. #defined slots/1. #defined small_slot/1.
#defined enrolled/2. #defined hist/3. #defined min_credits/2.
