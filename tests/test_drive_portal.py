"""Security and behavior tests for optional archive portal and Drive configuration."""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"installer"))
sys.path.insert(0,str(ROOT/"scripts"))

import drive_sync
from drive_wizard import gather, create_private
from configure_drive import enable_archive_in_env

spec=importlib.util.spec_from_file_location("report_portal",ROOT/"portal/app.py")
portal=importlib.util.module_from_spec(spec)
spec.loader.exec_module(portal)


class DriveAndPortalTests(unittest.TestCase):
    def test_existing_folder_names(self):
        self.assertEqual(drive_sync.DEST_NAMES["quarterly"],"Quaterly")
        self.assertEqual(drive_sync.DEST_NAMES["monthly"],"Monthly")

    def test_configuration_file_is_private(self):
        data={"client_id":"synthetic-id","client_secret":"synthetic-secret",
              "refresh_token":"synthetic-refresh","folder_id":"a_very_long_fake_folder_id"}
        with tempfile.TemporaryDirectory() as temp:
            target=Path(temp)/"secrets"/"google_drive.json"
            create_private(target,data)
            self.assertEqual(target.stat().st_mode & 0o777,0o600)
            self.assertEqual(drive_sync.config_from_file(target),data)
            with self.assertRaises(FileExistsError):
                create_private(target,data)
            os.chmod(target,0o644)
            with self.assertRaises(ValueError):
                drive_sync.config_from_file(target)

    def test_existing_installation_env_is_updated_safely(self):
        with tempfile.TemporaryDirectory() as temp:
            env=Path(temp)/".env"
            env.write_text("SMTP_ENABLED=false\\nREPORT_LANGUAGE=uk\\n")
            os.chmod(env,0o600)
            enable_archive_in_env(env)
            enable_archive_in_env(env)
            self.assertEqual(env.read_text().count("DRIVE_ARCHIVE_ENABLED=true"),1)
            self.assertIn("SMTP_ENABLED=false",env.read_text())
            self.assertEqual(env.stat().st_mode & 0o777,0o600)

    def test_wizard_disables_without_credentials(self):
        answers=iter(["n"])
        self.assertIsNone(gather("en",lambda _:next(answers),lambda _: "",lambda x:x=="y"))

    def test_wizard_accepts_oauth_details(self):
        answers=iter(["y","synthetic-id","a_very_long_fake_folder_id"])
        secrets=iter(["synthetic-client-secret","synthetic-refresh"])
        result=gather("uk",lambda _:next(answers),lambda _:next(secrets),
                      lambda x:x in ("y","так"))
        self.assertEqual(result["folder_id"],"a_very_long_fake_folder_id")
        self.assertEqual(result["refresh_token"],"synthetic-refresh")

    def test_report_library_does_not_index_symlinks(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            folder=root/"daily";folder.mkdir()
            valid="solar-daily-2026-11-27_2026-11-27.pdf"
            (folder/valid).write_bytes(b"%PDF-SYNTHETIC")
            (folder/"solar-daily-2026-11-26_2026-11-26.pdf").symlink_to(folder/valid)
            (folder/"random_secret.txt").write_text("SECRET")
            with patch.object(portal,"REPORTS",root):
                results=portal.list_reports()
            self.assertEqual(len(results),1)
            self.assertEqual(results[0]["filename"],valid)
            self.assertEqual(results[0]["url"],"/report/daily/"+valid)

    def test_sync_never_selects_invalid_file_names(self):
        class FakeDrive:
            config={"folder_id":"a_very_long_fake_folder_id"}
            def __init__(self):self.sent=[]
            def ensure_folder(self,parent,name,aliases=()):return name
            def update_file(self,folder,file):
                self.sent.append(file.name)
                return True
        with tempfile.TemporaryDirectory() as temp:
            folder=Path(temp)/"daily";folder.mkdir()
            valid="solar-daily-2026-11-27_2026-11-27.pdf"
            (folder/valid).write_bytes(b"test")
            (folder/"not-a-report.txt").write_bytes(b"test")
            fake=FakeDrive()
            self.assertEqual(drive_sync.sync_once(fake,Path(temp)),1)
            self.assertEqual(fake.sent,[valid])


if __name__=="__main__":
    unittest.main()
