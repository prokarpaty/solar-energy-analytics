"""Clean-room installation regression: portable Docker image builds."""
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

class CleanInstallBuildTests(unittest.TestCase):
    def test_release_build_does_not_require_host_network_entitlement(self):
        compose = (ROOT / "compose.release.yaml").read_text(encoding="utf-8")
        header = compose.split("    image:", 1)[0]
        self.assertIn("    build:", header)
        self.assertIn("      context: .", header)
        self.assertIn("      dockerfile: Dockerfile", header)
        self.assertNotIn("network: host", header)
        self.assertNotIn("network.host", header)

    def test_runtime_home_assistant_network_is_unchanged(self):
        compose = (ROOT / "compose.release.yaml").read_text(encoding="utf-8")
        self.assertIn("    network_mode: host", compose)

if __name__ == "__main__":
    unittest.main()
