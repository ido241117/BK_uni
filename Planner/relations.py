"""Tang du lieu tien quyet co nhan nguon, tu ban chup quan he mon cua moi chuong trinh
(``data/relations-snapshot.json``). Ban chup tao o nhanh ``research-pipeline``.

Nguon cua mot quan he trong dau vao bo giai (``source``):
    curriculum  co trong chuong trinh cua sinh vien
    inferred    suy ra tu chuong trinh KHAC: cung cap mon, cung loai, xuat hien trong
                it nhat ``INFER_MIN_SHARE`` so chuong trinh co ca hai mon, va mon do
                khong co quan he cung loai nao trong chuong trinh cua sinh vien
Chi suy ra tien quyet (TQ) va song hanh (SH); khuyen nghi (KN) khong suy ra; hoc truoc
(HT) bi bo tu 18/11.
"""

from __future__ import annotations

import collections
import json
from pathlib import Path
from typing import Any

INFER_TYPES = ("prerequisite", "corequisite")
INFER_MIN_SHARE = 0.5


# --- T14: tang du lieu tien quyet -------------------------------------------------

def enrich(fixture: dict[str, Any], snapshot: dict[str, Any]) -> dict[str, Any]:
    """Them quan he ``inferred`` cho mon thieu quan he trong chuong trinh cua sinh vien.

    Tra ve fixture moi; moi quan he co ``source``. Ghi ``unverified_prerequisites``:
    mon cua chuong trinh khong co quan he TQ/SH o bat ky nguon nao (co the that su
    khong co tien quyet, hoac du lieu thieu).
    """
    fx = json.loads(json.dumps(fixture))
    own_code = fx["curriculum"]["code"]
    in_curr = {cc["course_code"] for cc in fx["curriculum_courses"]}
    for r in fx["course_relations"]:
        r.setdefault("source", "curriculum")
    has_type = {(r["course_code"], r["type"]) for r in fx["course_relations"]}

    others = [cur for cur in snapshot["curricula"] if cur["code"] != own_code]
    support: collections.Counter = collections.Counter()
    for cur in others:
        for key in {(r["course_code"], r["related_course_code"], r["type"]) for r in cur["relations"]
                    if r["type"] in INFER_TYPES}:
            support[key] += 1
    code_sets = [set(cur["courses"]) for cur in others]
    both = {(c, rc): sum(1 for codes in code_sets if c in codes and rc in codes) for c, rc, _ in support}

    added = []
    for (c, rc, t), n in sorted(support.items()):
        if c not in in_curr or rc not in in_curr or (c, t) in has_type:
            continue
        share = n / both[(c, rc)] if both[(c, rc)] else 0
        if share >= INFER_MIN_SHARE:
            added.append({"course_code": c, "related_course_code": rc, "type": t, "source": "inferred",
                          "inferred_from": f"{n}/{both[(c, rc)]} chuong trinh khac"})
    fx["course_relations"] += added

    with_any = {r["course_code"] for r in fx["course_relations"] if r["type"] in INFER_TYPES}
    with_any |= {r["related_course_code"] for r in fx["course_relations"] if r["type"] in INFER_TYPES}
    fx["unverified_prerequisites"] = sorted(c for c in in_curr if c not in with_any)
    fx["relations_snapshot"] = snapshot.get("taken_at")
    return fx


def load(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))
