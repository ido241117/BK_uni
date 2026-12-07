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

            # ===================== Lộ trình: mỗi nút một bước, có kiểm tra =====================
            import re as _re
            page.on("dialog", lambda d: d.accept())  # confirm() của "không mở", "xóa phương án", "xóa dữ liệu"

            def wait_solve():
                page.wait_for_selector("#plan-message:not(:empty)", state="attached", timeout=10000)
                page.wait_for_selector("#plan-message:empty", state="attached", timeout=90000)

            def row_of(sem_label):
                return page.locator("#plan-board .tl-row", has=page.locator(".tl-code", has_text=sem_label))

            def codes_in(row):
                return sorted(t.strip() for t in row.locator(".bead .bead-head strong").all_inner_texts())

            page.click("#roadmap-link")
            page.wait_for_selector("#plan-board .tl-row", timeout=60000)
            page.wait_for_selector("#plan-kpi .kpi")
            step(page, "lo-trinh", "Vào Lộ trình: bảng chấm tròn bắt đầu từ kỳ tới, KPI ở trên")

            # [Môn đang học] một danh sách; thêm môn bằng ô tìm (không có danh sách dài), Đậu/Rớt ngay dòng đó.
            page.click("#open-start")
            page.wait_for_selector("#start-dialog[open]")
            assert page.locator("#remaining-list > *").count() == 0, "Popup không được hiện sẵn danh sách dài"
            assert page.locator("#start-dialog input[type=checkbox]").count() == 0
            page.fill("#remaining-search", "CO3001")
            page.locator("#remaining-list .add-hit", has_text="CO3001").first.click()
            row = page.locator("#doing-results .doing-row", has_text="CO3001")
            row.locator(".chip", has_text="Rớt").click()
            assert "is-fail" in row.get_attribute("class")
            step(page, "mon-dang-hoc", "Môn đang học: '+ Thêm' CO3001, chọn Rớt ngay trên dòng của nó")
            before = len(sent)
            page.click("#save-start")
            wait_solve()
            assert not page.locator("#start-dialog[open]").count(), "Lưu và giải lại phải đóng popup"
            assert len(sent) > before and '"CO3001":"fail"' in (sent[-1] or "").replace(" ", ""), "Lưu và giải lại làm mất Rớt"
            assert page.locator("#plan-board .bead", has=page.locator(".retake-mark")).filter(has_text="CO3001").count() > 0
            step(page, "dang-hoc-rot-giai", "Lưu và giải lại: lõi nhận Rớt CO3001, bảng có CO3001 'học lại'")
            page.click("#open-start")
            assert "is-fail" in page.locator("#doing-results .doing-row", has_text="CO3001").get_attribute("class"), "Mở lại mất Rớt"
            page.click("#start-dialog .dialog-close")

            # [Chấm môn] chọn → hàng sáng/mờ → Chuyển vào đây
            bead = page.locator("#plan-board .bead[draggable=true]").nth(2)
            code = bead.locator(".bead-head strong").inner_text().strip()
            bead.click()
            page.wait_for_selector("#bead-pop")
            step(page, "chon-mon", f"Bấm chấm {code}: bảng thao tác; hàng sáng = chuyển được, hàng mờ = không (kèm lý do)")
            page.locator(".move-here").last.click()
            page.wait_for_selector(".moved-dot")
            step(page, "cham-tron", f"'Chuyển vào đây': {code} sang kỳ mới, dấu • (chưa giải)")

            # [Bảng thao tác] Ghim / Bỏ ghim / Kỳ này không mở / Giả định rớt kỳ này
            def pop_for(nth):
                b = page.locator("#plan-board .bead[draggable=true]").nth(nth)
                c = b.locator(".bead-head strong").inner_text().strip()
                b.click()
                page.wait_for_selector("#bead-pop")
                return c
            c1 = pop_for(4)
            page.locator("#bead-pop .pop-action", has_text="Ghim vào kỳ").click()
            assert page.locator("#plan-board .bead", has_text=c1).locator(".pin-mark, .moved-dot").count() > 0
            pop_for_code = page.locator("#plan-board .bead[draggable=true]", has_text=c1).first
            pop_for_code.click()
            page.locator("#bead-pop .pop-action", has_text="Bỏ ghim").click()
            c2 = pop_for(5)
            page.locator("#bead-pop .pop-action", has_text="không mở môn này").click()
            page.wait_for_selector(f"#plan-board .chip:has-text('{c2} không mở')")
            c3 = pop_for(6)
            page.locator("#bead-pop .pop-action", has_text="Thử nếu rớt kỳ này").click()
            page.wait_for_selector(f"#plan-board .pending-line:has-text('học lại {c3}')")
            step(page, "thao-tac-mon", f"Ghim/bỏ ghim {c1}; {c2} 'không mở' (chip trên hàng); {c3} thử rớt (chờ xếp học lại)")

            # [Cài kỳ] hè: bật học hè + số TC muốn hiện ngay trên dòng kỳ
            page.locator("#plan-board .tl-row.thin .sem-menu").first.click()
            page.wait_for_selector("#sem-dialog[open]")
            page.check("#sem-off")
            page.fill("#sem-target", "6")
            page.locator("#sem-target").dispatch_event("change")
            page.click("#sem-dialog .dialog-close")
            page.wait_for_selector("#plan-board .target-tag:has-text('muốn 6')")
            step(page, "hoc-he", "Cài kỳ (hè): bật học hè, muốn 6 TC → dòng kỳ ghi '/ muốn 6 TC'")

            # [Mục tiêu & ưu tiên] môn muốn học
            page.click("#open-scenario")
            page.fill("#wanted-search", "CO30")
            page.wait_for_selector("#wanted-hits .free-hit", timeout=10000)
            page.locator("#wanted-hits .free-hit").first.click()
            page.click("#scenario-dialog .dialog-close")
            page.click("#pending-button")
            page.wait_for_selector("#pending-dialog[open]")
            step(page, "chua-giai", "Thay đổi chưa giải: liệt kê từng thay đổi, bỏ được từng mục")
            page.click("#pending-dialog .dialog-close")
            page.click("#run-plan")
            page.wait_for_selector("#pending-button[hidden]", state="attached", timeout=90000)
            page.wait_for_selector("#plan-kpi .kpi")
            assert page.locator(".moved-dot").count() == 0
            step(page, "giai-lai", "Giải lại: lõi tính, KPI so với lần trước, dấu • mất")

            # [Khóa kỳ] chụp nguyên kỳ lúc bấm, kể cả ô Tự chọn tự do chưa chọn môn (08/12 theo người dùng)
            def keys_in(row):
                return sorted(k.split("@")[0] for k in row.locator(".bead[data-key]").evaluate_all("els => els.map(e => e.dataset.key)"))
            rows = page.locator("#plan-board .tl-row:not(.thin)")
            filled = [i for i in range(rows.count()) if rows.nth(i).locator(".bead[data-key]").count()]
            target = next((i for i in filled if rows.nth(i).locator(".bead[data-key^='FREE_']").count()), filled[0])
            label = rows.nth(target).locator(".tl-code").inner_text().strip()
            kept = keys_in(rows.nth(target))
            rows.nth(target).locator(".sem-menu").click()
            page.check("#sem-freeze")
            page.click("#sem-dialog .dialog-close")
            page.wait_for_selector("#plan-board .frozen-tag")
            other = next(i for i in range(rows.count()) if i != target)
            rows.nth(other).locator(".sem-menu").click()
            page.fill("#sem-target", "9")
            page.locator("#sem-target").dispatch_event("change")
            page.click("#sem-dialog .dialog-close")
            page.click("#run-plan")
            page.wait_for_selector("#pending-button[hidden]", state="attached", timeout=90000)
            after = keys_in(row_of(label))
            assert after == kept, f"Kỳ đã khóa bị đổi: {kept} → {after}"
            assert '"frozen_semesters"' in (sent[-1] or "")
            step(page, "khoa-ky", f"Cài kỳ → Khóa {label} ({'có' if any(k.startswith('FREE_') for k in kept) else 'không có'} ô Tự chọn tự do): giải lại (kỳ khác muốn 9 TC) vẫn giữ đúng {len(kept)} môn/ô")

            # [Chi tiết môn] từ bảng thao tác
            page.locator("#plan-board .bead[draggable=true]", has_text="CO").first.click()
            page.wait_for_selector("#bead-pop")
            page.locator("#bead-pop .pop-action", has_text="Chi tiết môn").click()
            page.wait_for_selector("#course-menu[open]")
            page.wait_for_timeout(2000)
            step(page, "chi-tiet-mon", "Chi tiết môn: tiên quyết/song hành, kỳ đã mở, đề cương")
            page.click("#menu-close")

            # [Ô Tự chọn] bấm ô nào chọn môn thì ô đó biến mất ngay (chưa giải), "còn X/9" giảm
            free = "#plan-board .bead:not([draggable])"

            def free_state():
                texts = page.locator(free, has_text="Tự chọn tự do").all_inner_texts()
                found = [int(m.group(1)) for t in texts for m in [_re.search(r"còn (\d+)/9 TC", t)] if m]
                return (found[0] if found else 0), len(texts)

            left0, slots0 = free_state()
            assert left0 >= 6, f"Cần ít nhất 6 TC tự chọn tự do để thử, có {left0}"
            for i, (pick, want) in enumerate((("CH2023", left0 - 3), ("CH2053", left0 - 5)), start=1):
                page.locator(free, has_text="Tự chọn tự do").first.click()
                page.wait_for_selector("#pin-dialog[open]")
                page.fill("#pin-search", pick)
                page.locator("#pin-hits .remaining-item", has_text=pick).locator("button").first.click()
                page.wait_for_selector(f"#plan-board .bead:has-text('{pick}')")
                left, slots = free_state()
                assert left == want, f"Chọn {pick}: còn {left} TC, mong {want}"
                assert slots <= slots0 - i, f"Ô đã chọn môn vẫn còn hiện ({slots} ô)"
            step(page, "o-tu-chon", f"Bấm ô Tự chọn tự do → chọn CH2023, CH2053: ô đó biến mất, còn {left0}/9 → {left}/9 TC")

            # [Bỏ hết] quay về lần giải trước
            page.click("#pending-button")
            page.click("#pending-clear")
            page.wait_for_selector("#pending-button[hidden]", state="attached")
            assert page.locator(f"#plan-board .bead:has-text('CH2023')").count() == 0
            step(page, "bo-het", "Thay đổi chưa giải → 'Bỏ hết': về đúng lần giải trước")

            # [Kéo thả] chấm môn kéo sang hàng sáng (sự kiện HTML5 drag thật của trang)
            bead = page.locator("#plan-board .bead[draggable=true]").nth(3)
            code = bead.locator(".bead-head strong").inner_text().strip()
            bead.click()
            page.wait_for_selector("#bead-pop")
            lit = page.locator("#plan-board .tl-row.lit .tl-code")
            assert lit.count(), f"{code}: không có hàng nào chuyển được"
            dest = lit.last.inner_text().strip()
            page.keyboard.press("Escape")
            dt = page.evaluate_handle("() => new DataTransfer()")
            page.locator("#plan-board .bead[draggable=true]", has_text=code).first.dispatch_event("dragstart", {"dataTransfer": dt})
            row_of(dest).dispatch_event("dragover", {"dataTransfer": dt})
            row_of(dest).dispatch_event("drop", {"dataTransfer": dt})
            page.wait_for_selector(".moved-dot")
            assert code in codes_in(row_of(dest)), f"Kéo {code} sang {dest} không ăn"
            step(page, "keo-tha", f"Kéo thả {code} sang {dest}: chuyển như 'Chuyển vào đây', dấu • (chưa giải)")
            page.click("#pending-button")
            page.click("#pending-clear")
            page.wait_for_selector("#pending-button[hidden]", state="attached")

            # [Đổi môn khác cùng khối] chọn môn cho một ô tự chọn (khối có tên), rồi đổi môn đó sang môn khác cùng khối
            def pick_first(skip):
                page.wait_for_selector("#pin-dialog[open]")
                page.wait_for_selector("#pin-hits .remaining-item button", timeout=8000)
                item = page.locator("#pin-hits .remaining-item").filter(has_not_text=skip).first
                got = item.inner_text().split()[0]
                item.locator("button").click()
                page.wait_for_selector(f"#plan-board .bead:has-text('{got}')", timeout=8000)
                return got
            page.locator("#plan-board .bead:not([draggable])", has_text="nhóm").first.click()
            first = pick_first("§")
            page.locator("#plan-board .bead", has_text=first).first.click()
            page.wait_for_selector("#bead-pop")
            page.locator("#bead-pop .pop-action", has_text="Đổi môn khác cùng khối").click()
            second = pick_first(first)
            swapped = (first, second)
            assert page.locator("#plan-board .bead", has_text=first).count() == 0, f"{first} vẫn còn sau khi đổi"
            assert swapped, "Không thấy môn nào có 'Đổi môn khác cùng khối'"
            assert page.locator("#pending-button:not([hidden])").count()
            step(page, "doi-cung-khoi", f"Đổi môn khác cùng khối: {swapped[0]} → {swapped[1]} (chưa giải)")
            page.click("#pending-button")
            page.click("#pending-clear")
            page.wait_for_selector("#pending-button[hidden]", state="attached")

            # [Mục tiêu & ưu tiên] đưa ưu tiên thứ 2 lên đầu, đặt hạn tốt nghiệp kỳ chính muộn nhất → giải
            import json as _json
            prev = _json.loads(sent[-1])["preferences"]["order"]
            page.click("#open-scenario")
            page.wait_for_selector("#scenario-dialog[open]")
            page.locator("#result-options .priority-row").nth(1).locator("button").click()
            opts = page.locator("#graduate-by option").evaluate_all("os => os.map(o => o.value).filter(Boolean)")
            page.select_option("#graduate-by", opts[-1])
            step(page, "uu-tien", f"Mục tiêu & ưu tiên: đưa ưu tiên 2 lên đầu, hạn tốt nghiệp {opts[-1]}")
            page.click("#scenario-dialog .dialog-close")
            page.click("#run-plan")
            page.wait_for_selector("#pending-button[hidden]", state="attached", timeout=90000)
            body = _json.loads(sent[-1])
            assert body["preferences"]["order"][0] == prev[1] and body["graduate_by"] == opts[-1], body["preferences"]
            page.wait_for_selector("#plan-kpi .kpi")
            step(page, "uu-tien-giai", f"Giải lại: lõi nhận thứ tự ưu tiên mới ({prev[1]} lên đầu) và hạn {opts[-1]}")

            # [Phương án] lưu, mở, xóa
            page.fill("#plan-name", "Thử khóa kỳ")
            page.click("#save-plan")
            page.wait_for_selector("#save-message:has-text('Đã lưu')")
            page.click("#open-plans")
            page.wait_for_selector("#plans-dialog[open] .chip:has-text('Thử khóa kỳ')")
            step(page, "phuong-an", "Lưu phương án 'Thử khóa kỳ' → có trong Phương án đã lưu")
            n_before = len(sent)
            page.locator("#plans-dialog .chip:has-text('Thử khóa kỳ')").click()
            page.wait_for_selector("#current-plan:has-text('Thử khóa kỳ')")
            page.wait_for_selector("#pending-button[hidden]", state="attached", timeout=90000)
            assert len(sent) > n_before, "Mở phương án không giải lại"
            step(page, "mo-phuong-an", "Mở lại phương án 'Thử khóa kỳ': nạp kịch bản, tự giải lại, ghi 'Đang xem phương án'")
            page.click("#open-plans")
            page.wait_for_selector("#plans-dialog[open] .chip:has-text('Thử khóa kỳ')")
            page.locator("#plans-dialog [aria-label='Xóa phương án Thử khóa kỳ']").click()
            page.wait_for_selector("#plans-dialog .chip:has-text('Thử khóa kỳ')", state="detached")
            page.click("#plans-dialog .dialog-close")

            page.click("#open-compare")
            page.wait_for_selector("#compare-dialog[open]")
            step(page, "so-sanh", "So sánh: Đang xem vs Kế hoạch giảng dạy (chỉ số + môn đổi kỳ)")
            page.click("#compare-dialog .dialog-close")
            page.click("#open-details")
            page.wait_for_selector("#details-dialog[open]")
            step(page, "chi-tiet", "Chi tiết kết quả: yêu cầu của bạn (có khóa kỳ), mong muốn mềm")
            page.click("#details-dialog .dialog-close")

            page.wait_for_timeout(1200)  # chờ lưu cài đặt (800 ms)
            page.reload()
            page.wait_for_selector("#plan-board .tl-row", timeout=90000)
            page.wait_for_selector("#plan-kpi .kpi")
            page.wait_for_selector("#plan-board .frozen-tag")
            restored = store.settings and next(iter(store.settings.values()))
            step(page, "vao-lai", "Tải lại trang: kịch bản (khóa kỳ, Rớt, học hè) giữ theo tài khoản")

            # [Tài khoản] sáng/tối, đăng xuất, xóa dữ liệu
            page.click("#theme")
            assert page.get_attribute("html", "data-theme") in ("dark", "light")
            page.locator("button", has_text="Đăng xuất").click()
            page.wait_for_selector("#login-gate:not([hidden])")
            page.request.post(BASE + "/api/auth/google", headers={"origin": BASE}, data={"credential": "good-sv-thu" + "x" * 20})
            page.goto(BASE + "/")
            page.locator("button", has_text="Xóa dữ liệu").click()
            page.wait_for_selector("#login-gate:not([hidden])", timeout=15000)
            assert not store.users and not store.progress and not store.settings, "Xóa dữ liệu chưa xóa hết"
            step(page, "xoa-du-lieu", "Đăng xuất → về màn đăng nhập; đăng nhập lại → Xóa dữ liệu: kho trống")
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
