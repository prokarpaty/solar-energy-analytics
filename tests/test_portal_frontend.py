"""Smoke checks for the self-hosted HTML report library."""
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HTML = ROOT / "portal/site/index.html"
REPORT_TYPES = ("daily", "weekly", "monthly", "quarterly", "yearly")

class PortalParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = set()
        self.buttons = []
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.add(attrs["id"])
        if tag == "button" and "data-period" in attrs:
            self.buttons.append(attrs["data-period"])

class PortalFrontendTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.text = HTML.read_text(encoding="utf-8")
        cls.parser = PortalParser()
        cls.parser.feed(cls.text)

    def test_light_theme_and_responsive_layout(self):
        self.assertIn('content="light"',self.text)
        self.assertIn("color-scheme:light",self.text)
        self.assertIn("@media(max-width:760px)",self.text)

    def test_every_report_category_has_navigation_and_count(self):
        self.assertEqual(self.parser.buttons,["all",*REPORT_TYPES])
        for period in REPORT_TYPES:
            self.assertIn("count-"+period,self.parser.ids)
        self.assertIn("count-all",self.parser.ids)

    def test_search_sort_and_report_archive(self):
        for field in ("search","sort","total","pdfCount","last","reportSections","resultCount"):
            self.assertIn(field,self.parser.ids)
        self.assertIn('fetch("/api/reports"',self.text)
        self.assertIn('a.href=b[kind]',self.text)
        self.assertIn('a.rel="noopener noreferrer"',self.text)
        self.assertIn('document.createElement(',self.text)
        self.assertNotIn("innerHTML",self.text)

    def test_ukrainian_labels_and_pdf_html_actions(self):
        for word in ("Щоденні","Щотижневі","Щомісячні","Квартальні","Річні"):
            self.assertIn(word,self.text)
        self.assertIn('tr("↓  Download PDF","↓  Завантажити PDF")',self.text)
        self.assertIn('tr("↗  View interactive","↗  Переглянути")',self.text)

    def test_installation_language_drives_portal(self):
        self.assertIn('fetch("/api/config"',self.text)
        self.assertIn('document.documentElement.lang=LANG',self.text)
        self.assertIn('tr(t.label,t.uk)',self.text)
        self.assertIn('LANG=info.language==="uk"?"uk":"en"',self.text)
        self.assertIn('translateStatic()',self.text)

if __name__=="__main__":
    unittest.main()
