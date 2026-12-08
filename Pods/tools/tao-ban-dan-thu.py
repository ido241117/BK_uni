"""Tạo chữ dán giả đúng định dạng trang Tiến độ myBK (Ctrl+A, Ctrl+V) cho sinh viên năm 1, năm 2... để thử Pods.

Tên, MSSV, điểm đều bịa. Môn "đã học" lấy theo kế hoạch khuyến nghị của CTĐT (năm/kỳ), môn chưa học ghi "--".

Ví dụ (chạy trong thư mục Pods):
    .venv/Scripts/python tools/tao-ban-dan-thu.py --nam 1           # năm 1, đang học HK1 (chưa có môn đạt)
    .venv/Scripts/python tools/tao-ban-dan-thu.py --nam 1 --ky 2    # năm 1, đang học HK2 (đã xong HK1)
    .venv/Scripts/python tools/tao-ban-dan-thu.py --nam 2           # năm 2, đang học HK1 (đã xong 2 kỳ)
    .venv/Scripts/python tools/tao-ban-dan-thu.py --nam 2 --rot MT1003,PH1003   # thêm vài môn rớt
    .venv/Scripts/python tools/tao-ban-dan-thu.py --nganh DH_CQ_MT_NG_7480106_2024 --nam 3

Kết quả ghi ra Pods/.runtime/ban-dan-thu/<tên>.txt (git bỏ qua) và chép sẵn vào clipboard: vào Pods, chọn
"Dán từ myBK", bấm Ctrl+V, Nhập.
"""
import argparse
import random
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from pods import core_input as ci  # noqa: E402

# Ngành KHMT theo khóa có sẵn trong bản chụp CTĐT. Khóa không có CTĐT riêng thì Pods dùng CTĐT gần nhất (có báo).
KHMT = {2023: "DH_CQ_MT_KHM_2023", 2024: "DH_CQ_MT_NG_7480101_2024", 2026: "DH_CQ_MT_NG_7480101_2026"}
GRADES = [(9.5, "A+"), (8.7, "A"), (8.2, "B+"), (7.3, "B"), (6.6, "C+"), (5.8, "C"), (5.2, "D+")]


def main() -> None:
    cur = ci.current_semester()                     # vd "261" = HK1 2026–2027
    year_now = 2000 + int(cur[:2])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nam", type=int, default=2, help="sinh viên năm mấy (1..5), mặc định 2")
    ap.add_argument("--ky", type=int, choices=(1, 2), default=int(cur[2]) if cur[2] in "12" else 2,
                    help=f"đang học kỳ mấy của năm đó (mặc định theo hôm nay: {cur})")
    ap.add_argument("--nganh", help="mã CTĐT myBK (mặc định KHMT đúng khóa, thiếu khóa thì khóa gần nhất)")
    ap.add_argument("--rot", default="", help="mã môn rớt, cách nhau dấu phẩy (điểm F, không đạt)")
    ap.add_argument("--seed", type=int, default=1, help="đổi số này để ra bộ điểm khác")
    ap.add_argument("--khong-chep", action="store_true", help="không chép vào clipboard")
    a = ap.parse_args()

    cohort = year_now - a.nam + 1 if cur[2] != "2" else year_now - a.nam  # kỳ 2 thuộc năm học bắt đầu năm trước
    code = a.nganh or KHMT.get(cohort) or KHMT[min(KHMT, key=lambda y: abs(y - cohort))]
    curriculum = ci.find_curriculum(code)
    if not curriculum:
        sys.exit(f"Không thấy CTĐT {code} trong bản chụp.")
    src = ci.load_source(curriculum, [], {})
    done_terms = (a.nam - 1) * 2 + (a.ky - 1)       # số kỳ chính đã học xong
    failed = {c.strip().upper() for c in a.rot.split(",") if c.strip()}
    rnd = random.Random(a.seed)

    rows, seen, credits = [], set(), 0
    for it in sorted(src["items"], key=lambda x: (x["recommended_year"] or 9, x["recommended_term"] or 9)):
        c = it["course"]
        if c["code"] in seen:
            continue
        seen.add(c["code"])
        y, t = it["recommended_year"], it["recommended_term"]
        learned = y is not None and t is not None and (y - 1) * 2 + (t - 1) < done_terms
        if c["code"] in failed:
            rows.append((c, "3.5", "F"))
        elif learned:
            score, letter = rnd.choice(GRADES)
            rows.append((c, str(score), letter))
            credits += c["credits"] or 0
        else:
            rows.append((c, "--", "--"))

    total = curriculum.get("total_credits") or 128
    lines = ["myBk/app", "Tiến độ hoàn thành chương trình đào tạo", "Khoa Bịa",
             f"Ngành: {curriculum.get('name') or 'Ngành bịa'} - {code}", f"Áp dụng từ năm: {curriculum.get('cohort') or cohort}",
             "Họ và tên: SINH VIEN THU", f"Mã sinh viên: {cohort % 100:02d}99999", f"Mã lớp: XX{cohort % 100:02d}",
             f"Số tín chỉ tích lũy: {credits}/{total}", "Cập nhật cuối: 01/12/2026 08:00",
             "Stt\tMã môn học\tTên môn học\tĐiểm số\tĐiểm chữ\tTín chỉ\tĐạt\tGhi chú"]
    # Khối như trang Tiến độ myBK: Bắt buộc, từng nhóm tự chọn gốc (có danh sách môn), Tự chọn tự do.
    # Mỗi môn chỉ ở một khối (bộ đọc báo lỗi nếu trùng). Dòng khối: "tên\tđạt/cần\t\tKhối kiến thức Bắt buộc|Tự chọn".
    by_id = {it["course"]["id"]: it["course"]["code"] for it in src["items"]}
    row_of = {c["code"]: (c, sc, lt) for c, sc, lt in rows}
    passed = lambda code: row_of[code][1] not in ("--", "3.5")  # noqa: E731
    used, blocks = set(), []
    for g in src["groups"]:
        if g.get("parent_group_id") or g.get("pool_scope") == "any":
            continue
        members = [by_id[i] for i in g["member_course_ids"] if i in by_id and by_id[i] not in used]
        used.update(members)
        blocks.append((g["name"], "Tự chọn", g.get("required_credits") or 0, members))
    required = [c for c, _, _ in rows if c["code"] not in used]
    blocks.insert(0, ("Khối kiến thức bắt buộc", "Bắt buộc", sum(c["credits"] or 0 for c in required),
                      [c["code"] for c in required]))
    free = next((g for g in src["groups"] if g.get("pool_scope") == "any"), None)
    if free:
        blocks.append((free["name"], "Tự chọn", free.get("required_credits") or 0, []))
    i = 0
    for name, kind, need, members in blocks:
        got = sum(row_of[m][0]["credits"] or 0 for m in members if passed(m))
        lines.append(f"{name}\t{min(got, need) if kind == 'Tự chọn' else got}/{need}\t\tKhối kiến thức {kind}")
        for m in members:
            c, sc, lt = row_of[m]
            i += 1
            lines.append(f"{i}\t{c['code']}\t{c.get('name') or 'Môn'}\t{sc}\t{lt}\t{c['credits']}\t\t")
    text = "\n".join(lines)

    out = ROOT / ".runtime" / "ban-dan-thu"
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"nam{a.nam}-ky{a.ky}-{code}.txt"
    path.write_text(text, encoding="utf-8")
    copied = False
    if not a.khong_chep and sys.platform == "win32":
        subprocess.run(["clip"], input=text.encode("utf-16-le"), check=False)
        copied = True
    print(f"CTĐT {code} (khóa {cohort}), năm {a.nam} đang học kỳ {a.ky}: đã xong {done_terms} kỳ, "
          f"{sum(1 for _, s, _ in rows if s not in ('--', '3.5'))} môn đạt, {credits} TC, rớt {sorted(failed) or 'không'}")
    print(f"File: {path}")
    print("Đã chép vào clipboard: vào Pods → Dán từ myBK → Ctrl+V → Nhập." if copied else "Mở file, Ctrl+A, Ctrl+C rồi dán vào Pods.")


if __name__ == "__main__":
    main()
