"""Security invariants for opt-in Cloudflare Access → Google OAuth portal."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class GooglePortalLoginTests(unittest.TestCase):
    def test_default_portal_keeps_basic_auth(self):
        base = (ROOT / "compose.portal.yaml").read_text()
        nginx = (ROOT / "portal/nginx.conf").read_text()
        self.assertNotIn("google-auth:", base)
        self.assertIn("auth_basic_user_file", nginx)
        self.assertIn("auth_basic ", nginx)

    def test_google_overlay_has_no_public_oauth_port(self):
        compose = (ROOT / "compose.google-auth.yaml").read_text()
        self.assertIn("  google-auth:", compose)
        section = compose.split("  google-auth:", 1)[1].split("  report-web:", 1)[0]
        self.assertNotIn("    ports:", section)
        self.assertIn("read_only: true", section)
        self.assertIn("cap_drop: [ALL]", section)
        self.assertIn("no-new-privileges:true", section)
        self.assertIn("--email-domain=*", section)
        self.assertIn("client-secret-file", section)
        self.assertIn("cookie-secret-file", section)
        self.assertIn("cookie-secure=true", section)
        self.assertIn("https://solar.homelabx.org/oauth2/callback", section)
        self.assertIn("google_oauth_client_secret", section)
        self.assertIn("google_oauth_cookie_secret", section)
        self.assertNotIn("google_allowed_emails", section)
        self.assertNotIn("--authenticated-emails-file", section)
        self.assertNotIn("--skip-auth-route", section)

    def test_all_website_paths_are_google_protected(self):
        nginx = (ROOT / "portal/nginx.google.conf").read_text()
        self.assertIn("location /oauth2/ {", nginx)
        self.assertIn("location = /internal/google-authz {", nginx)
        self.assertIn("internal;", nginx)
        for path in ("location / {", "location /api/ {", "location /report/ {"):
            section = nginx.split(path, 1)[1].split("\n    }", 1)[0]
            self.assertIn("auth_request /internal/google-authz;", section)
        self.assertIn("error_page 401 = @google_signin;", nginx)
        self.assertIn("error_page 401 = @api_unauthorized;", nginx)
        self.assertNotIn("auth_basic ", nginx)
        device = nginx.split("location = /api/device/v1/live {", 1)[1].split("location /api/ {", 1)[0]
        self.assertIn("limit_except GET { deny all; }", device)
        self.assertIn('proxy_set_header Cookie "";\n'.strip(), device)
        app = (ROOT / "portal/app.py").read_text()
        self.assertIn("device_api.authorized(", app)
        self.assertIn("proxy_pass http://google-auth:4180;", nginx)
        self.assertIn("proxy_pass http://report-api:8080/internal/google-authz;", nginx)
        self.assertIn("proxy_set_header Cookie $http_cookie;", nginx)
        self.assertIn("proxy_set_header X-Auth-Request-Email \"\";", nginx)
        compose = (ROOT / "compose.google-auth.yaml").read_text()
        self.assertIn("GOOGLE_USERS_ENABLED:", compose)
        self.assertIn("GOOGLE_ADMIN_EMAIL:", compose)
        self.assertIn("google_users.py:/app/portal/google_users.py:ro", compose)


    def test_viewers_cannot_change_reporting_schedule(self):
        app = (ROOT / "portal/app.py").read_text()
        self.assertIn('actor["role"] != "admin"', app)
        self.assertIn('Legacy Basic Auth behavior is unchanged.', app)

    def test_no_google_secrets_in_application_env_example(self):
        example = (ROOT / ".env.example").read_text()
        self.assertNotIn("GOOGLE_OAUTH_CLIENT_SECRET=", example)
        self.assertNotIn("GOOGLE_OAUTH_COOKIE_SECRET=", example)


if __name__ == "__main__":
    unittest.main()
