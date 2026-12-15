import os
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from types import SimpleNamespace

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"portal"))
import app

class ReportAdminAccessTests(unittest.TestCase):
    def test_cf_admin_requires_verified_email(self):
        request=SimpleNamespace(headers={"Cf-Access-Jwt-Assertion":"synthetic"})
        with patch.object(app,"google_users",None), patch.dict(os.environ,{"SMTP_ADMIN_EMAIL":"admin@example.test"}):
            for identity, expected in ((None,False),({"email":"viewer@example.test"},False),({"email":"admin@example.test"},True)):
                with patch.object(app.access_auth,"verify_token",return_value=identity):
                    self.assertEqual(app.Handler.smtp_admin(request),expected)
    def test_google_role_takes_precedence(self):
        request=SimpleNamespace(headers={})
        for role,expected in (("viewer",False),("admin",True)):
            with patch.object(app,"google_users",SimpleNamespace(authorize=lambda cookie:{"role":role})):
                self.assertEqual(app.Handler.smtp_admin(request),expected)
    def test_cross_origin_rejected(self):
        request=SimpleNamespace(headers={"Origin":"https://evil.example.test","X-Solar-Admin-Action":"1"})
        with patch.dict(os.environ,{"PORTAL_PUBLIC_ORIGIN":"https://solar.example.test"}):
            self.assertFalse(app.access_auth.same_origin(request))
            request.headers["Origin"]="https://solar.example.test"
            self.assertTrue(app.access_auth.same_origin(request))
    def test_missing_jwt_denied(self):
        self.assertIsNone(app.access_auth.verify_token(""))
