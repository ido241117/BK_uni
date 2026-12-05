"""Kiểm tra giao diện bằng browser và dữ liệu giả, không gọi trường."""
from pathlib import Path
import sys
import threading
import time

import uvicorn
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "backend" / "tests"))
import pods.local_web as local_web
from test_student_snapshot import sample


def fake_connect(_username, _password, _semester):
    snapshot = sample()
    snapshot["semester_source"] = "mybk_current"
    student = snapshot["sources"]["student_info"]["response"]["data"]
    student.update({"firstName": "An", "lastName": "Nguyễn", "classCode": "MT23TEST", "applyForYear": 2023,
                    "major": {"nameVi": "Khoa học Máy tính"}, "teachingDep": {"nameVi": "Khoa Máy tính"}})
    snapshot["sources"]["curriculum_summary"] = {"status": "success", "response": {"data": {
        "sotctl": "40/120", "tbtlhe10": "8.0/10", "tbtlhe4": "3.2/4"}}}
    snapshot["sources"]["progress"]["response"]["data"].append({
        "khoikienthucid": 20, "tenkhoikienthuc": "Điều kiện tốt nghiệp", "loainhomkhoikienthuc": "DIEUKIEN_TOTNGHIEP",
        "tcyeucau": 0, "tcdat": 0, "mhyeucau": 0, "mhdat": 0, "mamonhoc": "LANG", "tenmonhoc": "Điều kiện ngoại ngữ",
        "sotc": 0, "diemdat": "0", "hoanthanh": "0"})
    return snapshot


def main():
    local_web.HOSTS.add("127.0.0.1:18765")
    local_web.ORIGINS.add("http://127.0.0.1:18765")
    app = local_web.create_app(connect=fake_connect,
        catalog_lookup=lambda _: {"status": "matched", "name": "Khoa học Máy tính", "verification": "unverified"},
        history_lookup=lambda code, term: {"course_code": code, "target_term": term, "history": [
            {"term": "261", "status": "recorded"}, {"term": "253", "status": "not_recorded"}]})
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=18765, log_level="error", access_log=False))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and time.monotonic() < deadline:
            time.sleep(.05)
        if not server.started:
            raise RuntimeError("Không khởi động được web thử")
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe", headless=True)
            context = browser.new_context(viewport={"width": 1440, "height": 1000})
            page = context.new_page()
            page.goto("http://127.0.0.1:18765/", wait_until="networkidle")
            page.locator("#username").fill("fake-user")
            page.locator("#password").fill("fake-password")
            page.locator("#connect-button").click()
            page.locator("#dashboard").wait_for(state="visible")
            assert page.locator("#credit-total").inner_text() == "40/120"
            assert page.locator("#gpa-ten").inner_text() == "8.0/10"
            assert page.locator("#profile-name").inner_text() == "Nguyễn An"
            assert page.get_by_text("Đi tiếp cùng Pods").count() == 0
            assert page.locator(".profile-panel").count() == 0
            assert page.locator("#course-rows tr").count() == 3
            page.locator("#course-search").fill("EXT")
            assert page.locator("#course-rows tr").count() == 1
            assert "EXT" in page.locator("#course-rows").inner_text()
            page.get_by_role("button", name="Xem lịch sử mở môn EXT").click()
            page.locator("#history-dialog").wait_for(state="visible")
            page.get_by_text("Có ghi nhận", exact=True).wait_for(state="visible")
            assert "Không thấy bản ghi" in page.locator("#history-content").inner_text()
            page.locator("#history-close").click()
            assert not page.locator("#history-dialog").evaluate("e => e.open")
            page.locator("#course-search").fill("")
            page.screenshot(path=str(ROOT / ".runtime" / "dashboard-fake-check.png"), full_page=True)
            page.locator("#roadmap-link").click()
            page.locator("#roadmap-connected").wait_for(state="visible")
            assert page.locator(".roadmap-disabled").is_disabled()
            assert "Elective" in page.locator("#requirement-rows").inner_text()
            assert "6 TC" in page.locator("#requirement-rows").inner_text()
            assert "Outside" not in page.locator("#requirement-rows").inner_text()
            assert "Điều kiện ngoại ngữ" in page.locator("#special-condition-rows").inner_text()
            assert "myBK chưa báo đạt" in page.locator("#special-condition-rows").inner_text()
            page.screenshot(path=str(ROOT / ".runtime" / "roadmap-fake-check.png"), full_page=True)
            page.set_viewport_size({"width": 390, "height": 844})
            page.reload(wait_until="networkidle")
            page.locator("#roadmap-connected").wait_for(state="visible")
            road_width = page.evaluate("({viewport: document.documentElement.clientWidth, content: document.documentElement.scrollWidth})")
            if road_width["content"] > road_width["viewport"]:
                raise AssertionError(f"Mobile roadmap overflow: {road_width}")
            page.goto("http://127.0.0.1:18765/", wait_until="networkidle")
            page.locator("#dashboard").wait_for(state="visible")
            width = page.evaluate("({viewport: document.documentElement.clientWidth, content: document.documentElement.scrollWidth})")
            if width["content"] > width["viewport"]:
                raise AssertionError(f"Mobile overflow: {width}")
            page.screenshot(path=str(ROOT / ".runtime" / "dashboard-mobile-fake-check.png"), full_page=True)
            page.locator("#theme").click()
            assert page.locator("html").get_attribute("data-theme") == "dark"
            page.screenshot(path=str(ROOT / ".runtime" / "dashboard-mobile-dark-fake-check.png"), full_page=True)
            page.locator("#disconnect").click()
            page.locator("#connect-section").wait_for(state="visible")
            page.goto("http://127.0.0.1:18765/roadmap", wait_until="networkidle")
            page.locator("#roadmap-disconnected").wait_for(state="visible")
            assert page.locator("#roadmap-connected").is_hidden()
            browser.close()
        print("Fake browser check: dashboard, roadmap, mobile, theme and disconnect passed.")
    finally:
        server.should_exit = True
        thread.join(timeout=5)


if __name__ == "__main__":
    main()
