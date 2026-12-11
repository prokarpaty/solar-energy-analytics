"""Offline regression tests for admin-managed Google portal users."""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "portal"))
import google_users as g


class GoogleUsersTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db_patch = patch.object(g, "_DB", Path(self.temp.name) / "users.sqlite3")
        self.db_patch.start()
        self.addCleanup(self.db_patch.stop)
        self.env_patch = patch.dict(os.environ, {
            "GOOGLE_USERS_ENABLED": "true",
            "GOOGLE_ADMIN_EMAIL": "Owner@Example.com",
        })
        self.env_patch.start()
        self.addCleanup(self.env_patch.stop)
        g.initialize()
        self.owner = {"email": "owner@example.com", "role": "admin"}

    def test_bootstrap_only_once(self):
        self.assertEqual(g.account("owner@example.com"), self.owner)
        g.save_user(self.owner, "other@example.com", "viewer", True)
        g.initialize()
        self.assertEqual(len(g.list_users(self.owner)["users"]), 2)

    def test_no_access_without_valid_google_session(self):
        with patch.object(g, "verified_email", return_value=None):
            self.assertIsNone(g.authorize("bogus"))
        with patch.object(g, "verified_email", return_value="stranger@example.com"):
            self.assertIsNone(g.authorize("signed-cookie"))
        with patch.object(g, "verified_email", return_value="owner@example.com"):
            self.assertEqual(g.authorize("signed-cookie")["role"], "admin")

    def test_admin_add_disable_enable_delete_viewer(self):
        g.save_user(self.owner, "viewer@example.com", "viewer", True)
        self.assertEqual(g.account("viewer@example.com")["role"], "viewer")
        g.save_user(self.owner, "viewer@example.com", "viewer", False)
        self.assertIsNone(g.account("viewer@example.com"))
        g.save_user(self.owner, "viewer@example.com", "viewer", True)
        g.delete_user(self.owner, "viewer@example.com")
        self.assertIsNone(g.account("viewer@example.com"))
        self.assertGreaterEqual(len(g.list_users(self.owner)["audit"]), 5)

    def test_viewer_cannot_manage_users(self):
        viewer = {"email": "viewer@example.com", "role": "viewer"}
        with self.assertRaises(PermissionError):
            g.list_users(viewer)
        with self.assertRaises(PermissionError):
            g.save_user(viewer, "friend@example.com", "viewer", True)
        with self.assertRaises(PermissionError):
            g.delete_user(viewer, "owner@example.com")

    def test_no_self_lockout_or_last_admin_removal(self):
        for action in (
            lambda: g.save_user(self.owner, "owner@example.com", "viewer", True),
            lambda: g.save_user(self.owner, "owner@example.com", "admin", False),
            lambda: g.delete_user(self.owner, "owner@example.com"),
        ):
            with self.assertRaises(ValueError):
                action()
        self.assertIsNotNone(g.account("owner@example.com"))

    def test_admin_promotion_and_demote_with_second_admin(self):
        g.save_user(self.owner, "second@example.com", "admin", True)
        g.save_user(self.owner, "second@example.com", "viewer", True)
        self.assertEqual(g.account("second@example.com")["role"], "viewer")
        g.save_user(self.owner, "second@example.com", "admin", True)
        self.assertEqual(g.account("second@example.com")["role"], "admin")

    def test_invalid_email_and_role(self):
        for email in ("", "../x", "not-an-email", "a@" + "x" * 300 + ".com"):
            with self.assertRaises(ValueError):
                g.save_user(self.owner, email, "viewer", True)
        with self.assertRaises(ValueError):
            g.save_user(self.owner, "user@example.com", "superuser", True)
        with self.assertRaises(ValueError):
            g.save_user(self.owner, "user@example.com", "viewer", "true")


if __name__ == "__main__":
    unittest.main()
