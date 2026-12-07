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
            page.locator("#course-groups details summary").first.click()
            page.locator("#course-groups select.status-fix").first.select_option("not-started")
            page.wait_for_selector("#course-meta:has-text('Đã sửa')", timeout=10000)
            step(page, "hieu-chinh", "Môn & khối: Hiệu chỉnh một môn sang 'Chưa học' — lõi sẽ xếp lại môn này")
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
