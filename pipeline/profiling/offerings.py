"""Offering history of the HCMUT database behind recurring ``offered_terms`` inference.

    cd pipeline
    python -m profiling.offerings --pull   # backend API -> profiling/reports/hcmut/offering-history.json
    python -m profiling.offerings          # snapshot -> profiling/reports/hcmut/offerings.md and stdout

``--pull`` reads every curriculum of the backend (read-only GET, the API of
instances/importers/hcmut/fetch_curriculum.py; the backend must run) and keeps a compact
snapshot: each curriculum's course codes and each course's offered terms. The history is stored
per course: the pull checks that a course has the same history in every curriculum that lists it.
Without ``--pull`` the report is built from the snapshot alone.

Term codes are ``YYS`` (S = 1, 2 regular, 3 summer; QD 285 Dieu 6.1).
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.error
import urllib.request
from collections import Counter
from datetime import date
from pathlib import Path
from typing import Any

API = "http://[::1]:3210/api/"  # the backend listens on IPv6 only; "localhost" may resolve to IPv4
REPORTS = Path(__file__).resolve().parent / "reports" / "hcmut"
SNAPSHOT = REPORTS / "offering-history.json"
OUT = REPORTS / "offerings.md"
KHMT = "CS-2023-KHMT"
CURRICULA = Path(__file__).resolve().parents[1] / "instances" / "hcmut" / "curricula"
TOTAL_BINS = [(1, 1), (2, 2), (3, 3), (4, 5), (6, 9), (10, 14), (15, 18), (19, 99)]
THRESHOLDS = (1, 2, 3, 4, 5, 6)


# --- pull ------------------------------------------------------------------------------------

def _get(path: str) -> Any:
    for attempt in range(8):
        try:
            time.sleep(0.1)
            with urllib.request.urlopen(API + path, timeout=120) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            if exc.code != 429:
                raise
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"API keeps refusing (429): {path}")


def _pages(path: str) -> list[dict[str, Any]]:
    out, page = [], 1
    while True:
        data = _get(f"{path}{'&' if '?' in path else '?'}page={page}&take=100")
        if isinstance(data, list):  # some endpoints are not paged
            return data
        out += data["data"]
        if not data.get("pagination", {}).get("hasNextPage"):
            return out
        page += 1


def fetch() -> dict[str, Any]:
    """Backend -> raw rows {curriculum code: {"courses": [{"id", "code"}], "opened": [[course id, term]]}}."""
    raw: dict[str, Any] = {}
    for cur in _pages("curricula"):
        raw[cur["code"]] = {
            "courses": [{"id": it["course_id"], "code": it["course"]["code"]}
                        for it in _pages(f"curricula/{cur['id']}/courses")],
            "opened": [[r["course_id"], r["semester_code"]]
                       for r in _pages(f"curricula/{cur['id']}/opened-semesters")],
        }
    return raw


def snapshot(raw: dict[str, Any], pulled: str) -> dict[str, Any]:
    """Raw rows -> {"pulled", "curricula": {code: [course codes]}, "history": {course: [terms]}}.

    Raises when an offering names a course outside its curriculum, or when a course has a
    different history in two curricula (the history would then not be per course)."""
    curricula: dict[str, list[str]] = {}
    seen: dict[str, set[frozenset[str]]] = {}
    for code, data in raw.items():
        code_of = {c["id"]: c["code"] for c in data["courses"]}
        curricula[code] = sorted(set(code_of.values()))
        terms: dict[str, set[str]] = {}
        for course_id, term in data["opened"]:
            if course_id not in code_of:
                raise ValueError(f"{code}: offering of a course outside the curriculum: {course_id}")
            terms.setdefault(code_of[course_id], set()).add(term)
        for course, ts in terms.items():
            seen.setdefault(course, set()).add(frozenset(ts))
    differ = sorted(c for c, versions in seen.items() if len(versions) > 1)
    if differ:
        raise ValueError(f"history differs between curricula for {len(differ)} courses, e.g. {differ[:5]}")
    history = {c: sorted(next(iter(v))) for c, v in sorted(seen.items())}
    return {"pulled": pulled, "api": API, "curricula": dict(sorted(curricula.items())), "history": history}


# --- figures ---------------------------------------------------------------------------------

def focus_offering(focus: str = KHMT) -> dict[str, Any] | None:
    """The offering input of ``focus`` after the window rule (instances.importers.hcmut.offerings):
    each course's ``offered_terms`` (None = assumed offered in every type) and the courses whose
    ``allowed_terms`` exclude the summer. None when the curriculum file is missing."""
    path = CURRICULA / focus / "curriculum.json"
    if not path.exists():
        return None
    courses = json.loads(path.read_text(encoding="utf-8"))["courses"]
    terms = {c["id"]: tuple(c["offered_terms"]) if c.get("offered_terms") else None for c in courses}
    return {
        "courses": len(courses),
        "every_type": sorted(c for c, t in terms.items() if t == (1, 2, 3)),
        "restricted": {c: list(t) for c, t in sorted(terms.items()) if t is not None and t != (1, 2, 3)},
        "assumed": sorted(c for c, t in terms.items() if t is None),
        "no_summer": sorted(c["id"] for c in courses
                            if c.get("allowed_terms") is not None and 3 not in c["allowed_terms"]),
    }


def figures(snap: dict[str, Any], focus: str = KHMT) -> dict[str, Any]:
    """Counts of the offering history; ``focus`` is one curriculum reported on its own."""
    hist = {c: set(t) for c, t in snap["history"].items()}
    codes = set().union(*map(set, snap["curricula"].values())) if snap["curricula"] else set()
    window = sorted(set().union(*hist.values())) if hist else []
    per_term = Counter(t for ts in hist.values() for t in ts)
    totals = [len(ts) for ts in hist.values()]

    def by_type(kind: str) -> Counter:
        return Counter(sum(1 for t in ts if t[-1] == kind) for ts in hist.values())

    summers = {c: sorted(t for t in ts if t[-1] == "3") for c, ts in hist.items()}
    biggest_summer = max((t for t in window if t[-1] == "3"), key=lambda t: per_term[t], default=None)
    only_summer = Counter(s[0] for s in summers.values() if len(s) == 1)
    focus_codes = set(snap["curricula"].get(focus, []))
    focus_hist = {c: hist[c] for c in focus_codes if c in hist}
    return {
        "curricula": len(snap["curricula"]),
        "codes": len(codes),
        "with_history": len(hist),
        "without_history": len(codes - set(hist)),
        "window": window,
        "terms_by_type": {k: sum(1 for t in window if t[-1] == k) for k in "123"},
        "per_term": dict(sorted(per_term.items())),
        "total_bins": [(lo, hi, sum(1 for x in totals if lo <= x <= hi)) for lo, hi in TOTAL_BINS],
        "at_most": {n: sum(1 for x in totals if x <= n) for n in THRESHOLDS},
        "by_type": {k: dict(sorted(by_type(k).items())) for k in "123"},
        "patterns": Counter("+".join(sorted({t[-1] for t in ts})) for ts in hist.values()).most_common(),
        "biggest_summer": biggest_summer,
        "only_summer": dict(sorted(only_summer.items())),
        "any_summer": sum(1 for s in summers.values() if s),
        "any_summer_but_biggest": sum(1 for s in summers.values() if any(t != biggest_summer for t in s)),
        "focus": {
            "code": focus,
            "courses": len(focus_codes),
            "without_history": len(focus_codes - set(hist)),
            "at_most": {n: sum(1 for ts in focus_hist.values() if len(ts) <= n) for n in THRESHOLDS},
            "any_summer": sum(1 for c in focus_hist if summers[c]),
            "any_summer_but_biggest": sum(1 for c in focus_hist if any(t != biggest_summer for t in summers[c])),
        },
    }


def render(f: dict[str, Any], pulled: str, offering: dict[str, Any] | None = None) -> list[str]:
    def row(cells) -> str:
        return "| " + " | ".join(str(c) for c in cells) + " |"

    w, k, big = f["window"], f["terms_by_type"], f["biggest_summer"]
    names = {"1": "first", "2": "second", "3": "summer"}
    bins = [(f"{lo}" if lo == hi else f"{lo}+" if hi == 99 else f"{lo}–{hi}", n) for lo, hi, n in f["total_bins"]]
    fo = f["focus"]
    L = [
        "# Offering history in the HCMUT database",
        "",
        f"Written by `python -m profiling.offerings` from `offering-history.json` (pulled {pulled} from the",
        "backend). Do not edit by hand. Current use (docs/core/CONSTRAINTS.md, H8): infer",
        "`offered_terms` from the latest two academic years, assume open without recent history,",
        "then apply persistent human reviews, named-term overrides and optional `offering_soft`.",
        "",
        "## Coverage",
        "",
        (f"- Curricula {f['curricula']}; distinct course codes {f['codes']}; with an offering history "
         f"{f['with_history']}; without any {f['without_history']} (assumed offered already)."),
        ("- The history is per course: a course has the same history in every curriculum that lists it "
         "(checked at pull)."),
        f"- Terms in the history: {w[0]}–{w[-1]}, {len(w)} terms: {k['1']} first, {k['2']} second, "
        f"{k['3']} summer." if w else "- No terms in the history.",
        "",
        "## Recorded offerings per course",
        "",
        row(["Terms offered", *(b for b, _ in bins)]),
        row(["---"] * (len(bins) + 1)),
        row(["Courses", *(n for _, n in bins)]),
        "",
        "Courses a threshold \"at most N offerings, assumed offered\" would cover:",
        "",
        row(["N", *f["at_most"]]),
        row(["---"] * (len(f["at_most"]) + 1)),
        row(["All courses with history", *f["at_most"].values()]),
        row([fo["code"], *fo["at_most"].values()]),
        "",
        "## By term type",
        "",
    ]
    for t in "123":
        counts = ", ".join(f"{n}: {c}" for n, c in f["by_type"][t].items())
        L.append(f"- Offered in how many of the {k[t]} {names[t]} terms (count: courses): {counts}.")
    pats = ", ".join(f"{'/'.join(names[x] for x in p.split('+'))} {n}" for p, n in f["patterns"])
    L += [f"- Term types a course ran in: {pats}.", "",
          "## Courses offered per term", "",
          row(["Term", *f["per_term"]]), row(["---"] * (len(f["per_term"]) + 1)),
          row(["Courses", *f["per_term"].values()]), ""]
    if big:
        L += [
            "## The largest summer",
            "",
            f"- Summer {big} lists {f['per_term'][big]} courses, the most of any summer. Courses whose "
            f"only summer is it: {f['only_summer'].get(big, 0)} (only-summer counts per summer: "
            + ", ".join(f"{t}: {n}" for t, n in f["only_summer"].items()) + ").",
            (f"- Courses with any summer offering: {f['any_summer']}; without counting {big}: "
             f"{f['any_summer_but_biggest']}. {fo['code']} ({fo['courses']} courses, "
             f"{fo['without_history']} without history): {fo['any_summer']}, without {big}: "
             f"{fo['any_summer_but_biggest']}."),
            "",
        ]
    if offering:
        restricted = ", ".join(f"{c}: {'/'.join(str(t) for t in ts)}" for c, ts in offering["restricted"].items())
        L += [
            f"## Offering input of {fo['code']} (after the window rule)",
            "",
            ("Read from the curriculum file that `python -m instances.importers.hcmut.offerings` writes "
             "(window 2024-25 and 2025-26, then human reviews)."),
            "",
            (f"- Courses {offering['courses']}: offered in every term type {len(offering['every_type'])}; "
             f"restricted {len(offering['restricted'])} ({restricted}); "
             f"no recent offering, assumed offered {len(offering['assumed'])} "
             f"({', '.join(offering['assumed'])})."),
            (f"- Never in summer by the team placement rule (`allowed_terms` = 1/2): "
             f"{len(offering['no_summer'])} ({', '.join(offering['no_summer'])})."),
            "",
        ]
    return L


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--pull", action="store_true", help="refresh the snapshot from the backend first")
    args = ap.parse_args(argv)
    if args.pull:
        SNAPSHOT.parent.mkdir(parents=True, exist_ok=True)
        SNAPSHOT.write_text(json.dumps(snapshot(fetch(), date.today().isoformat()), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    snap = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    text = "\n".join(render(figures(snap), snap["pulled"], focus_offering())) + "\n"
    OUT.write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
