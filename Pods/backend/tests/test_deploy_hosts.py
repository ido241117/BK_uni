"""Deploy 10/12 (pods.io.vn trên Cloud Run): www chuyển hướng về domain chính, /api/health không bị chặn host."""
import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from pods import local_web, settings


class DeployHostsTest(unittest.TestCase):
    def test_redirect_hosts(self):
        with patch.dict(os.environ, {"PODS_PUBLIC_ORIGIN": "https://pods.io.vn"}):
            self.assertEqual(settings.redirect_hosts(), frozenset({"www.pods.io.vn"}))
        with patch.dict(os.environ, {"PODS_PUBLIC_ORIGIN": "", "RENDER_EXTERNAL_URL": ""}):
            self.assertEqual(settings.redirect_hosts(), frozenset())

    def test_www_redirects_and_health_ignores_host(self):
        env = {"PODS_PUBLIC_ORIGIN": "https://pods.io.vn"}
        with patch.dict(os.environ, env), patch.object(local_web, "REDIRECT_HOSTS", frozenset({"www.pods.io.vn"})):
            client = TestClient(local_web.create_app(), base_url="https://www.pods.io.vn")
            r = client.get("/roadmap?x=1", follow_redirects=False)
            self.assertEqual((r.status_code, r.headers["location"]), (301, "https://pods.io.vn/roadmap?x=1"))
            other = TestClient(local_web.create_app(), base_url="https://abc.internal")
            self.assertEqual(other.get("/api/health").json(), {"status": "ok"})
            self.assertEqual(other.get("/api/session").status_code, 403)

    def test_privacy_page(self):
        client = TestClient(local_web.create_app(allow_test_client=True))
        page = client.get("/privacy")
        self.assertEqual(page.status_code, 200)
        self.assertIn("Mật khẩu không được lưu", page.text)
        self.assertEqual(page.headers["Strict-Transport-Security"], "max-age=31536000")
        self.assertEqual(client.get("/assets/privacy.css").status_code, 200)


if __name__ == "__main__":
    unittest.main()
