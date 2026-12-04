"""Verify the actual installer script and its optional portal startup path."""
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "install.sh"


class InstallerPortalLaunchTests(unittest.TestCase):
    def test_bash_syntax(self):
        result = subprocess.run(["bash", "-n", str(SCRIPT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def run_mock_install(self, enabled=True, needs_sudo=False):
        with tempfile.TemporaryDirectory() as tmp:
            project = Path(tmp) / "project"
            tools = Path(tmp) / "bin"
            tools.mkdir()
            project.mkdir()
            (project / "installer").mkdir()
            (project / "secrets").mkdir()
            shutil.copy2(SCRIPT, project / "install.sh")
            (project / "installer/bootstrap.sh").write_text("#!/bin/bash\nexit 0\n")
            (project / "installer/preflight.py").write_text("pass\n")
            (project / "installer/wizard.py").write_text(
                "from pathlib import Path\n"
                "Path('.env').write_text('REPORT_WEB_ENABLED=" + str(enabled).lower()
                + "\\nAPP_UID=1000\\nAPP_GID=1000\\n')\n"
                "Path('secrets/web_htpasswd').write_text('admin:$2y$hash')\n"
            )
            (project / "deploy.sh").write_text(
                '#!/bin/bash\necho "deploy:$*" >> "$TEST_CALL_LOG"\n'
            )
            # The test harness may itself run as root inside Docker; emulate
            # a regular installation owner without changing the host identity.
            fakeid = tools / "id"
            fakeid.write_text('#!/bin/bash\nif [[ "$1" == -u ]]; then echo 1000; else /usr/bin/id "$@"; fi\n')
            fakeid.chmod(0o755)
            docker = tools / "docker"
            docker.write_text(
                '#!/bin/bash\necho "docker:$*" >> "$TEST_CALL_LOG"\n'
                'if [[ "$1" == info && "${MOCK_DOCKER_NEEDS_SUDO:-0}" == 1 '
                '&& "${MOCK_VIA_SUDO:-0}" != 1 ]]; then exit 1; fi\n'
            )
            fakesudo = tools / "sudo"
            fakesudo.write_text(
                '#!/bin/bash\necho "sudo:$*" >> "$TEST_CALL_LOG"\n'
                'if [[ "$1" == -v ]]; then exit 0; fi\n'
                'MOCK_VIA_SUDO=1 exec "$@"\n'
            )
            fakesudo.chmod(0o755)
            docker.chmod(0o755)
            fakecurl = tools / "curl"
            fakecurl.write_text('#!/bin/bash\nprintf 401\n')
            fakecurl.chmod(0o755)
            fakehtpasswd = tools / "htpasswd"
            fakehtpasswd.write_text("#!/bin/bash\nexit 0\n")
            fakehtpasswd.chmod(0o755)
            log = Path(tmp) / "calls.txt"
            env = os.environ.copy()
            env["PATH"] = str(tools) + os.pathsep + env["PATH"]
            env["TEST_CALL_LOG"] = str(log)
            env["MOCK_DOCKER_NEEDS_SUDO"] = "1" if needs_sudo else "0"
            result = subprocess.run(
                ["bash", "install.sh"], cwd=project, env=env,
                input="\n\nn\n", capture_output=True, text=True, timeout=30
            )
            lines = log.read_text() if log.exists() else ""
            return result, lines

    def test_enabled_portal_started_without_extra_prompt(self):
        result, calls = self.run_mock_install(enabled=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("docker:compose -p solar-portal -f compose.portal.yaml up -d report-api report-web", calls)
        self.assertIn("http://127.0.0.1:8088/live.html", result.stdout)
        self.assertIn("Portal is running", result.stdout)
        self.assertNotIn("Start web portal now?", result.stdout)
        self.assertNotIn("deploy:--start", calls)

    def test_enabled_portal_uses_sudo_when_docker_socket_denied(self):
        result, calls = self.run_mock_install(enabled=True, needs_sudo=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("sudo:-v", calls)
        self.assertIn("sudo:docker compose -p solar-portal -f compose.portal.yaml up -d report-api report-web", calls)
        self.assertIn("sudo:docker compose -p solar-portal -f compose.portal.yaml ps", calls)
        self.assertIn("Portal is running", result.stdout)
        self.assertNotIn("deploy:--start", calls)

    def test_disabled_portal_never_uses_sudo_compose(self):
        result, calls = self.run_mock_install(enabled=False, needs_sudo=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("sudo:docker compose", calls)
        self.assertNotIn("deploy:--start", calls)

    def test_disabled_portal_not_started(self):
        result, calls = self.run_mock_install(enabled=False)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertNotIn("docker:compose", calls)
        self.assertNotIn("Portal is running", result.stdout)
        self.assertNotIn("deploy:--start", calls)


if __name__ == "__main__":
    unittest.main()
