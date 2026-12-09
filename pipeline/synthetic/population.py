"""Step 1: student traits and interests.

Traits are independent of each other and of ability. A share ``p_no_major`` declares no major
(``specialization`` None: the fall-back specialization, 5 courses from all of group C; plan D12). The English requirement
(``english_met``) is met at entrance (0), after a later main semester (k), or never (None);
then the English courses count as passed (transfer credit, README section 3). Each kind of draw has its own
random stream, so changing a parameter value never changes the underlying draws:
the preferred maximum is ``round(mean + sd * z)``, the summer use is ``u < p_summer`` and the
missing major is ``u < p_no_major`` with ``z`` and ``u`` drawn once.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

import numpy as np

_STREAM_POP = 2
_STREAM_INTERESTS = 5
_STREAM_ENGLISH = 7
_STREAM_MAJOR = 9


@dataclass(frozen=True)
class Student:
    id: int
    theta: float               # ability, N(0, 1)
    specialization: str | None   # None: no declared major (fall-back specialization)
    preferred_load: tuple[int, int]
    summer_opt_in: bool        # summer user: registers courses in summers
    summer_load: int           # credits per summer for a summer user
    interests: tuple[str, ...] = ()
    english_met: int | None = None   # main semesters finished when the English requirement is met

    def row(self) -> dict:
        d = asdict(self)
        d["specialization"] = self.specialization or ""
        d["preferred_load"] = f"{self.preferred_load[0]}-{self.preferred_load[1]}"
        d["interests"] = "|".join(self.interests)
        d["english_met"] = "" if self.english_met is None else self.english_met
        return d


def interest_weights(cur, spec: str) -> dict[str, int]:
    """Tag -> number of the specialization's own courses (major group) carrying it."""
    tags = cur.course_tags()
    w: dict[str, int] = {}
    for c in cur.major_group_members(spec):
        for t in tags.get(c, ()):
            w[t] = w.get(t, 0) + 1
    return dict(sorted(w.items()))


def sample_students(n: int, pop: dict, seed: int, cur=None) -> list[Student]:
    """``pop``: [population] at base values."""
    rng = np.random.default_rng([seed, _STREAM_POP])
    rng_int = np.random.default_rng([seed, _STREAM_INTERESTS])
    rng_en = np.random.default_rng([seed, _STREAM_ENGLISH])
    rng_major = np.random.default_rng([seed, _STREAM_MAJOR])
    en_lo, en_hi = pop["english_later_after"]
    specs = pop["specializations"]
    lo, hi = pop["preferred_max_range"]
    weights = {s: interest_weights(cur, s) for s in [*specs, None]} if cur is not None else {}
    out = []
    for i in range(n):
        theta = float(rng.standard_normal())
        spec = specs[int(rng.integers(len(specs)))]
        if float(rng_major.uniform()) < pop["p_no_major"]:
            spec = None
        z = float(rng.standard_normal())
        u_summer = float(rng.uniform())
        s_lo, s_hi = pop["summer_load_range"]
        summer_load = int(rng.integers(s_lo, s_hi + 1))
        top = int(np.clip(round(pop["preferred_max_mean"] + pop["preferred_max_sd"] * z), lo, hi))
        interests: tuple[str, ...] = ()
        w = weights.get(spec)
        if w:
            k = int(rng_int.integers(pop["interests_min"], pop["interests_max"] + 1))
            tags = list(w)
            prob = np.array([w[t] for t in tags], float)
            pick = rng_int.choice(len(tags), size=min(k, len(tags)), replace=False, p=prob / prob.sum())
            interests = tuple(sorted(tags[j] for j in pick))
        # English requirement: met at entrance, after a later main semester, or never.
        u_entry, u_later = rng_en.uniform(size=2)
        k_later = int(rng_en.integers(en_lo, en_hi + 1))
        english = 0 if u_entry < pop["english_at_entry"] else k_later if u_later < pop["english_later"] else None
        out.append(Student(i, theta, spec, (top - pop["preferred_band_width"], top),
                           u_summer < pop["p_summer"], summer_load, interests, english))
    return out
