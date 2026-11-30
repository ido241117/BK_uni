% =====================================================================
% exogenous.lp : input imposed by an authority (faculty, examination
% board, training office), neither part of the regulation nor a wish of
% the student
%
% Two kinds of exogenous input:
%
% 1. Overrides of a regulation function at single arguments.  Unlike a
%    student wish, an override may also make plans possible that the
%    regulation alone would not allow.  The only function overridden here
%    is the offering function:
%      offer_x(E, I, true)    course E is offered in term I
%      offer_x(E, I, false)   course E is not offered in term I
%    (e.g. an elective that does not run for lack of registrations or of a
%    lecturer, or an additional summer class).
%
% 2. Exogenous sets and additional constraints, written with the set
%    declarations of encoding.lp (empty/subseteq/equal/card/sum), e.g. the
%    set E of foundational modules imposed by the examination board in the
%    Cognitive Systems example of Hahn et al.:
%      in(fm1, e).  card(e, leq, 2).  equal(int(s, f), e).
%
% This file only holds facts of the instance at hand; it is empty by
% default.
% =====================================================================

#defined offer_x/3.

% Examples (commented out):
% CO3089 does not run in term 7, and CO3117 gets an additional class in the
% summer term 9.
% offer_x(co3089, 7, false).
% offer_x(co3117, 9, true).
% After an academic warning, term 7 is capped at 14 credits.
% sum(s(7), c, leq, 14).
