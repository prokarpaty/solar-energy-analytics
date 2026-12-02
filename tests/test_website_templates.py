import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "portal/site"

class WebsiteTemplatesTests(unittest.TestCase):
    def test_both_pages_load_shared_assets(self):
        for page in ("index.html", "live.html"):
            html = (SITE / page).read_text(encoding="utf-8")
            for asset in ("templates.css", "template-manager.js"):
                self.assertEqual(html.count("/assets/" + asset), 1)

    def test_all_templates_and_persistence(self):
        js = (SITE / "assets/template-manager.js").read_text(encoding="utf-8")
        css = (SITE / "assets/templates.css").read_text(encoding="utf-8")
        for name in ("classic", "professional", "minimal", "energy-flow", "compact", "glass", "industrial", "premium", "eco", "cyber", "bento", "nordic", "material", "ocean", "sunset", "monochrome", "retro", "terminal", "editorial", "high-contrast"):
            self.assertIn('["' + name + '",', js)
            if name != "classic":
                self.assertIn("data-template=" + name, css.replace(chr(34), ""))
        for token in ("localStorage.getItem", "localStorage.setItem", "aria-pressed", "solar-live-theme"):
            self.assertIn(token, js)

    def test_existing_sensor_fix_and_endpoints(self):
        live = (SITE / "live.html").read_text(encoding="utf-8")
        archive = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertIn("reading.textContent=hasReading(r)", live)
        self.assertIn("filtered.filter(hasReading)", live)
        self.assertIn('fetch("/api/live"', live)
        self.assertIn("setInterval(refresh,10000)", live)
        self.assertIn('fetch("/api/reports"', archive)
