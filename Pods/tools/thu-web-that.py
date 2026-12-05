"""Thử luồng web local bằng stdin ẩn; chỉ in thống kê, không lưu thông tin cá nhân."""
import getpass
import json
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.request import HTTPCookieProcessor, Request, build_opener


def main():
    username = getpass.getpass("SSO username (khong hien): ")
    password = getpass.getpass("SSO password (khong hien): ")
    semester = input("Ky can kiem tra (de trong de myBK tu chon): ").strip() or None
    opener = build_opener(HTTPCookieProcessor(CookieJar()))
    body = json.dumps({"username": username, "password": password, "semester": semester}).encode("utf-8")
    del username, password
    origin = "http://127.0.0.1:8765"
    try:
        request = Request(origin + "/api/connect", data=body,
                          headers={"Content-Type": "application/json", "Origin": origin}, method="POST")
        with opener.open(request, timeout=90) as response:
            result = json.load(response)
        del body
        data = result["data"]
        print("Ket noi web:", "thanh cong" if result["connected"] else "chua thanh cong")
        print("Ky:", data["semester"], "nguon:", data["semester_source"])
        print("Trang thai nguon:", data["source_status"])
        print("So khoi:", len(data["groups"]), "lan hoc:", len(data["attempts"]), "ma tren lich:", len(data["schedule"]))
        print("Thong ke tich luy:", data.get("academic_summary", {}).get("status", "not_available"))
        print("Doi chieu CTDT:", data["catalog"]["status"], "lo trinh da san sang:", data["plan_available"])
        with opener.open(origin + "/api/session", timeout=5) as response:
            print("Phien web:", "hoat dong" if json.load(response)["connected"] else "khong hoat dong")
        request = Request(origin + "/api/disconnect", data=b"", headers={"Origin": origin}, method="POST")
        with opener.open(request, timeout=5) as response:
            print("Ngat ket noi:", "thanh cong" if not json.load(response)["connected"] else "that bai")
        print("Chi luu phien tam trong bo nho; khong ghi mat khau, token hay snapshot ra file/database.")
        return 0
    except HTTPError as error:
        print("Kiem tra web khong thanh cong: HTTP", error.code)
    except Exception:
        print("Kiem tra web khong thanh cong: network_or_response_error")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
