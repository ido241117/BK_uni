"""Recompute the arithmetic of the worked example in docs/latex/main.tex, Section "Example: Cognitive Systems".

    cd pipeline
    python docs/latex/examples.py

The data are those of the example (Example 1 of Hahn et al. with the grading rules of BAMA-O 2013):
credits per module and the grades of semesters 1 and 2. Prints the passed-or-pending credits after
semester 3, the credits before the thesis in the completion, and the GPA of the record.
"""
from decimal import ROUND_DOWN, Decimal

CREDITS = {**{f"bm{i}": 9 for i in (1, 2, 3)}, **{f"fm{i}": 6 for i in (1, 2, 3)},
           **{f"am{i}{j}": 6 for i in (1, 2, 3) for j in (1, 2)}, **{f"pm{i}": 12 for i in (1, 2, 3)},
           "im": 15, "msc": 30}
A1 = ["bm1", "bm3", "fm1", "am12"]
A2 = ["bm2", "am21", "pm1"]
A3 = ["im", "pm3", "am31"]
GRADES = {"bm1": "1.7", "bm3": "2.3", "fm1": "1.3", "am12": "2.0", "bm2": "5.0", "am21": "2.7", "pm1": "1.7"}
PASS = Decimal("4.0")


def passed(m: str) -> bool:
    return m not in GRADES or Decimal(GRADES[m]) <= PASS     # pending (no grade) counts as passed


def main() -> None:
    per_term = [sum(CREDITS[m] for m in a if passed(m)) for a in (A1, A2, A3)]
    print(f"passed or pending credits per semester 1-3: {per_term}, total {sum(per_term)}")
    before_thesis = sum(per_term) + CREDITS["bm2"]            # completion: bm2 retaken in semester 4
    print(f"credits before the thesis in semester 5: {before_thesis}")
    graded = [m for m in GRADES if passed(m)]
    points = sum(Decimal(GRADES[m]) * CREDITS[m] for m in graded)
    weight = sum(CREDITS[m] for m in graded)
    gpa = (points / weight).quantize(Decimal("0.1"), rounding=ROUND_DOWN)   # truncated after one decimal
    print(f"GPA of the record: {points}/{weight} = {points / weight} -> {gpa} ({len(graded)} passed modules)")


if __name__ == "__main__":
    main()
