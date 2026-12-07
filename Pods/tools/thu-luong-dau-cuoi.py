"""Kịch bản đầu cuối trang Tổng quan + Lộ trình (07/12), bấm trên browser thật bằng Playwright.

Dữ liệu bịa (fake_khmt_paste), Google giả, kho RAM: không đụng tài khoản thật, không gọi trường. Chi tiết môn đọc
(chỉ SELECT) schema bk_uni trong DB Pods nếu có Pods/.runtime/supabase-url.
Chạy: Pods/.venv/Scripts/python Pods/tools/thu-luong-dau-cuoi.py [thư_mục_ảnh]
"""
from pathlib import Path
import os
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "tests"))
os.environ["PODS_GOOGLE_CLIENT_ID"] = "test-client.apps.googleusercontent.com"

import uvicorn  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

import pods.local_web as local_web  # noqa: E402
from pods import store as store_mod  # noqa: E402
from test_account import fake_verify  # noqa: E402
from test_core import fake_khmt_paste  # noqa: E402

PORT = 18766
BASE = f"http://127.0.0.1:{PORT}"
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / ".runtime" / "e2e"
steps = []


def step(page, name, note):
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{len(steps) + 1:02d}-{name}.png"
    page.screenshot(path=str(path), full_page=False)
    steps.append((name, note, path.name))
    print(f"[{len(steps):02d}] {name}: {note}")


def main():
    local_web.HOSTS = local_web.HOSTS | {f"127.0.0.1:{PORT}"}
    local_web.ORIGINS = local_web.ORIGINS | {BASE}
    store = store_mod.MemoryStore()
    url = (ROOT / ".runtime" / "supabase-url")
    if url.exists():  # đề cương / kỳ đã mở: đọc thật từ DB Pods (chỉ SELECT), phần còn lại vẫn kho RAM
        store.course_detail = store_mod.PostgresStore(url.read_text(encoding="utf-8").strip()).course_detail
    app = local_web.create_app(store=store, google_verify=fake_verify)
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="error", access_log=False))
    threading.Thread(target=server.run, daemon=True).start()
    for _ in range(50):
        if server.started:
            break
        time.sleep(0.1)
    errors = []
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=os.environ.get("PODS_BROWSER", "msedge"))
        page = browser.new_page(viewport={"width": 1366, "height": 860})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: m.type == "error" and "ERR_FAILED" not in m.text and errors.append(m.text))
        page.route("https://accounts.google.com/**", lambda r: r.abort())  # không gọi Google thật
        sent = []
        page.on("request", lambda r: "/api/core-plan" in r.url and sent.append(r.post_data))

        try:
            page.goto(BASE + "/")
            page.wait_for_selector("#login-gate:not([hidden])")
            step(page, "dang-nhap", "Vào trang: chỉ thấy màn hình đăng nhập Google")

            page.request.post(BASE + "/api/auth/google", headers={"origin": BASE}, data={"credential": "good-sv-thu" + "x" * 20})
            page.reload()
            page.wait_for_selector("#connect-section:not([hidden])")
            step(page, "chon-cach", "Đăng nhập xong: chọn dán từ myBK hoặc myBK SSO (không còn PDF)")

            page.fill("#paste", fake_khmt_paste())
            page.click("#import-button")
            page.wait_for_selector("#dashboard:not([hidden])", timeout=20000)
            step(page, "tong-quan", "Dán tiến độ (dữ liệu bịa): Tổng quan đầy đủ (hồ sơ, tín chỉ, khối, môn), lưu theo tài khoản")
            # 07/12: Hiệu chỉnh như BK_uni: một nút ở đầu bảng → 3 nút mỗi môn → nháp → Lưu một lần; TC tính lại.
            total_before = int(page.inner_text("#credit-total").split("/")[0])
            assert page.locator("#course-groups select.status-fix").count() == 0, "Còn ô chọn ở từng dòng"
            page.fill("#course-search", "CO1005")
            page.locator("#course-search").dispatch_event("input")
            page.click("#adjust-toggle")
            page.locator("#course-groups button[aria-label='CO1005: Chưa học']").first.click()
            page.wait_for_selector("#adjust-count:has-text('1 thay đổi chưa lưu')")
            step(page, "hieu-chinh", "Hiệu chỉnh: bấm nút ở đầu bảng, mỗi môn có Đạt/Đang học/Chưa học; CO1005 → Chưa học (chưa lưu)")
            page.click("#adjust-save")
            page.wait_for_selector("#course-meta:has-text('Đã lưu')", timeout=10000)
            assert int(page.inner_text("#credit-total").split("/")[0]) == total_before - 3, "Tổng TC không tính lại"
            assert "Bạn sửa: Chưa học" in page.inner_text("#course-groups")
            step(page, "hieu-chinh-luu", "Lưu: tổng TC giảm 3 (CO1005), nhãn 'Bạn sửa: Chưa học'; lõi sẽ xếp lại môn này")
            page.fill("#course-search", "")
            page.locator("#course-search").dispatch_event("input")
            page.locator("#course-groups details summary").first.click()
            # 07/12: bấm tên môn trong bảng → Chi tiết môn; gõ không dấu tra môn ngoài CTĐT → đề cương.
            page.locator("#course-groups .course-open").first.click()
            page.wait_for_selector(".detail-dialog[open] .detail-section", timeout=20000)
            step(page, "chi-tiet-tong-quan", "Tổng quan: bấm tên môn trong bảng → Chi tiết môn (quan hệ, kỳ đã mở, đề cương)")
            page.locator(".detail-dialog[open] .icon-button").click()
            page.fill("#course-search", "thi nghiem hoa huu co")
            page.wait_for_selector("#catalog-hits .catalog-hit", timeout=10000)
            page.locator("#catalog-hits .catalog-hit", has_text="CH2053").click()
            page.wait_for_selector(".detail-dialog[open] .outline-part", timeout=20000)
            assert "CH2053" in page.locator("#detail-title").inner_text()
            step(page, "tra-mon-bat-ky", "Gõ 'thi nghiem hoa huu co' (không dấu): ra môn ngoài CTĐT, bấm CH2053 → đề cương")
            page.locator(".detail-dialog[open] .icon-button").click()
            page.fill("#course-search", "")
            page.locator("#course-search").dispatch_event("input")
            page.click("[data-panel=grades]")
            step(page, "bang-diem", "Bảng điểm từ bản dán")

            # Môn đang học: đánh dấu qua popup "Môn đang học" của trang Lộ trình.
            page.click("#roadmap-link")
            page.wait_for_selector("#plan-board .tl-row", timeout=60000)
            step(page, "lo-trinh", "Vào Lộ trình: bảng chấm tròn bắt đầu từ kỳ tới, KPI ở trên")

            page.click("#open-start")
            page.fill("#remaining-search", "CO3001")
            page.wait_for_timeout(800)
            page.locator("#remaining-list input[type=checkbox]").first.check()
            step(page, "mon-dang-hoc", "Popup môn đang học: tìm CO3001, đánh dấu, chọn khối")
            page.click("#save-start")
            page.wait_for_selector("#plan-board .tl-row", timeout=60000)
            # Trang có CSP chặn eval nên chờ bằng selector: lõi tính xong thì #plan-message rỗng.
            page.wait_for_selector("#plan-message:not(:empty)", state="attached", timeout=10000)
            page.wait_for_selector("#plan-message:empty", state="attached", timeout=90000)

            bead = page.locator("#plan-board .bead[draggable=true]").nth(2)
            code = bead.locator(".bead-head strong").inner_text().strip()
            bead.click()
            page.wait_for_selector("#bead-pop")
            step(page, "chon-mon", f"Bấm chấm {code}: chấm tô đặc, bảng thao tác; hàng sáng = chuyển được, hàng mờ = không (kèm lý do)")
            page.locator(".move-here").last.click()
            page.wait_for_selector(".moved-dot")
            step(page, "cham-tron", f"Bấm 'Chuyển vào đây': {code} sang kỳ mới, có dấu • (chưa giải), nút 'Thay đổi chưa giải'")

            page.click("#open-start")
            page.locator("#doing-results .chip", has_text="Rớt").first.click()
            step(page, "dang-hoc-rot", "Popup Môn đang học: Đậu/Rớt cho môn kỳ hiện tại (không chiếm bảng)")
            # 07/12: trước đây "Lưu và tính lại" xóa sạch Đậu/Rớt rồi mới giải → chọn Rớt không có tác dụng.
            before = len(sent)
            page.click("#save-start")
            page.wait_for_selector("#plan-message:not(:empty)", state="attached", timeout=10000)
            page.wait_for_selector("#plan-message:empty", state="attached", timeout=90000)
            assert len(sent) > before and '"fail"' in (sent[-1] or ""), "Lưu và tính lại làm mất lựa chọn Rớt"
            assert page.locator("#plan-board .retake-mark").count() > 0, "Bảng không hiện môn học lại sau khi chọn Rớt"
            step(page, "dang-hoc-rot-giai", "Lưu và tính lại: lõi nhận Rớt, bảng hiện lần học rớt và học lại")
            if page.locator("#start-dialog[open]").count():
                page.click("#start-dialog .dialog-close")

            page.locator("#plan-board .tl-row.thin .sem-menu").first.click()
            page.wait_for_selector("#sem-dialog[open]")
            page.check("#sem-off")
            page.fill("#sem-target", "6")
            page.locator("#sem-target").dispatch_event("change")
            step(page, "hoc-he", "Nút ⋯ cạnh tên kỳ hè: popup bật học hè, số TC muốn")
            page.click("#sem-dialog .dialog-close")

            page.click("#open-scenario")
            page.fill("#wanted-search", "CO30")
            page.wait_for_selector("#wanted-hits .free-hit", timeout=10000)
            page.locator("#wanted-hits .free-hit").first.click()
            page.click("#scenario-dialog .dialog-close")
            page.click("#pending-button")
            page.wait_for_selector("#pending-dialog[open]")
            step(page, "chua-giai", "Thay đổi chưa giải: chuyển môn, rớt, học hè, môn muốn học; bỏ được từng mục")
            page.click("#pending-dialog .dialog-close")

            page.click("#run-plan")
            page.wait_for_selector("#pending-button[hidden]", state="attached", timeout=90000)
            page.wait_for_selector("#plan-kpi .kpi")
            step(page, "giai-lai", "Bấm Giải lại: lõi CP-SAT tính, KPI so với lần trước, dấu • mất")

            page.locator("#plan-board .bead[draggable=true]", has_text="CO").first.click()
            page.wait_for_selector("#bead-pop")
            page.locator("#bead-pop .pop-action", has_text="Chi tiết môn").click()
            page.wait_for_selector("#course-menu[open]")
            page.wait_for_timeout(2500)
            step(page, "chi-tiet-mon", "Chi tiết môn: tiên quyết/song hành, kỳ đã mở, đề cương (từ DB Pods, chép từ BK_uni)")
            page.click("#menu-close")

            # 07/12: chọn môn cho ô Tự chọn tự do (chưa giải): ô trừ ngay "còn X/9" → X-3; chọn đủ thì ô biến mất.
            import re as _re
            free = "#plan-board .bead:not([draggable])"

            def free_left():
                texts = page.locator(free, has_text="Tự chọn tự do").all_inner_texts()
                found = [int(m.group(1)) for t in texts for m in [_re.search(r"còn (\d+)/9 TC", t)] if m]
                return (found[0] if found else 0), len(texts)

            left0, slots0 = free_left()
            assert left0 >= 6, f"Cần ít nhất 6 TC tự chọn tự do để thử, có {left0}"
            for pick, want in (("CH2023", left0 - 3), ("CH2053", left0 - 5)):
                page.locator(free, has_text="Tự chọn tự do").first.click()
                page.wait_for_selector("#pin-dialog[open]")
                page.fill("#pin-search", pick)
                page.locator("#pin-hits .remaining-item", has_text=pick).locator("button").first.click()
                page.wait_for_selector(f"#plan-board .bead:has-text('{pick}')")
                left, slots = free_left()
                assert left == want, f"Chọn {pick}: còn {left} TC, mong {want}"
            assert slots < slots0, "Ô tự chọn không giảm"
            step(page, "o-tu-chon", f"Chọn CH2023 (3 TC), CH2053 (2 TC) cho ô Tự chọn tự do: còn {left0}/9 → {left}/9 TC, bớt ô ngay khi chưa giải")

            page.click("#open-compare")
            page.wait_for_selector("#compare-dialog[open]")
            step(page, "so-sanh", "So sánh: Đang xem vs Kế hoạch giảng dạy (chỉ số + môn đổi kỳ)")
            page.click("#compare-dialog .dialog-close")

            page.click("#open-details")
            page.wait_for_selector("#details-dialog[open]")
            step(page, "chi-tiet", "Chi tiết kết quả: yêu cầu của bạn, mong muốn mềm gồm S12")
            page.click("#details-dialog .dialog-close")

            page.wait_for_timeout(1200)  # chờ lưu cài đặt (800 ms)
            page.reload()
            page.wait_for_selector("#plan-board .tl-row", timeout=90000)
            page.wait_for_selector("#plan-kpi .kpi")
            restored = store.settings and next(iter(store.settings.values()))
            step(page, "vao-lai", "Tải lại trang: kịch bản giữ theo tài khoản")
        except Exception:
            OUT.mkdir(parents=True, exist_ok=True)
            page.screenshot(path=str(OUT / "LOI.png"))
            print("LỖI ở bước sau:", steps[-1][0] if steps else "đầu", "| lỗi JS:", errors)
            (OUT / "core-plan-cuoi.json").write_text(sent[-1] if sent else "", encoding="utf-8")
            raise
        browser.close()
    server.should_exit = True
    print("Cài đặt lưu:", sorted((restored or {}).get("scenario", {}).keys()) if restored else "KHÔNG CÓ")
    print("Lỗi JS:", errors or "không có")
    print("Ảnh:", OUT)


if __name__ == "__main__":
    main()
