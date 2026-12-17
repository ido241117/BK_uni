"""Tìm tên API học kỳ trong JS myBK, chỉ in đường dẫn và không ghi phiên."""
import getpass
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from pods.mybk_sso import _authenticate, _new_transport


class Scripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.src = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() == "script":
            src = dict(attrs).get("src")
            if src:
                self.src.append(src)


def main():
    username = getpass.getpass("SSO username (khong hien): ")
    password = getpass.getpass("SSO password (khong hien): ")
    transport = _new_transport()
    try:
        token, _ = _authenticate(username, password, transport=transport)
        del username, password
        page_url = "https://mybk.hcmut.edu.vn/app/he-thong-quan-ly/sinh-vien/tkb"
        status, _, body = transport("GET", page_url, {"user-agent": "Pods/0.1 myBK connector"}, None, 15)
        if status != 200:
            print("Khong doc duoc trang myBK")
            return 1
        parser = Scripts()
        parser.feed(body.decode("utf-8", "replace"))
        urls = []
        for src in parser.src:
            url = urljoin(page_url, src)
            p = urlsplit(url)
            if p.scheme == "https" and p.hostname == "mybk.hcmut.edu.vn" and p.path.endswith(".js"):
                urls.append(url)
        print("So JS cung hostname:", len(urls))
        for url in urls:
            status, _, data = transport("GET", url, {"user-agent": "Pods/0.1 myBK connector"}, None, 20)
            print("Asset:", urlsplit(url).path.rsplit("/", 1)[-1], "HTTP", status, "bytes", len(data))
            if status != 200:
                continue
            text = data.decode("utf-8", "replace")
            # Only print static API-like strings, never HTML, cookies or tokens.
            fragments = set(re.findall(r'["\']([^"\'\r\n]{2,160})["\']', text))
            relevant = sorted(x for x in fragments if re.search(r'(semester|hocky|hoc-ky|nam-hoc)', x, re.I)
                              and re.search(r'(current|active|present|/|default|schedule|nam-hoc|hoc-ky)', x, re.I))
            if relevant:
                print("JS:", urlsplit(url).path.rsplit("/", 1)[-1], "len", len(data), "matches", len(relevant))
                for value in relevant[:30]: print(" ", value[:160])
            if urlsplit(url).path.endswith("studentSchedulePage.js"):
                for match in re.finditer(r"currentSemesterYear|v1/semester-year/short", text):
                    print("Context:", text[max(0, match.start()-180):match.end()+220].replace("\n", " "))
        status, _, payload = transport("GET", "https://mybk.hcmut.edu.vn/api/v1/semester-year/short?null",
                                       {"authorization": token, "accept": "application/json"}, None, 20)
        print("Semester API HTTP:", status)
        if status == 200:
            result = json.loads(payload.decode("utf8"))
            value = result.get("data") if isinstance(result, dict) else None
            print("Semester API code:", result.get("code"), "data_type:", type(value).__name__)
            rows = value if isinstance(value, list) else value.get("content", []) if isinstance(value, dict) else []
            print("Semester rows:", len(rows))
            if rows and isinstance(rows[0], dict):
                print("Row keys:", sorted(rows[0]))
                for row in rows[:3]:
                    print("Row sample:", {k: v for k, v in row.items() if re.search(r'(code|name|current|active|date|start|end)', k, re.I)})
        return 0
    except Exception:
        print("Khong the khao sat ma nguon myBK")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
