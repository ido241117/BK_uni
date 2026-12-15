"""Semester code YYS <-> term index of the ASP encodings (shared by both ASP adapters)."""
from __future__ import annotations

import re

from planner.asp.model.facts import FixtureError

SEMESTER = re.compile(r"^(\d\d)([123])$")


class Calendar:
    """Semester code YYS -> engine term index; term 1 is the first code of ``semesters``.

    The engine numbers terms continuously (1, 2, summer, 1, 2, summer...), so the index is
    computed from the code, not from the position in the list (a fixture may omit summers).
    """

    def __init__(self, semesters: list[str]):
        bad = [s for s in semesters if not SEMESTER.match(s)]
        if bad:
            raise FixtureError(f"the ASP solver needs YYS semester codes (e.g. 251, 253), got {bad[:3]}")
        first = SEMESTER.match(semesters[0])
        self.year0, self.part0 = int(first.group(1)), int(first.group(2))

    @property
    def enroll_part(self) -> int:
        return self.part0

    def index(self, code: str) -> int:
        m = SEMESTER.match(code)
        if not m:
            raise FixtureError(f"bad semester code: {code}")
        return (int(m.group(1)) - self.year0) * 3 + (int(m.group(2)) - self.part0) + 1

    def code(self, index: int) -> str:
        k = (index - 1) + (self.part0 - 1)
        return f"{self.year0 + k // 3:02d}{k % 3 + 1}"
