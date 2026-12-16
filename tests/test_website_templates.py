import unittest
from pathlib import Path

SITE = Path(__file__).resolve().parents[1] / "portal/site"

class WebsiteTemplatesTests(unittest.TestCase):
    def test_both_pages_load_shared_assets(self):
        for page in ("index.html", "live.html"):
            html = (SITE / page).read_text(encoding="utf-8")
            for asset in ("templates.css", "template-manager.js"):
                self.assertEqual(html.count("/assets/" + asset), 1)

    def test_compact_heading_shared_on_portal_tabs(self):
        for page in ("index.html", "live.html", "statistics.html", "settings.html", "scheduler.html"):
            with self.subTest(page=page):
                html = (SITE / page).read_text(encoding="utf-8")
                self.assertEqual(html.count("/assets/portal-heading.css"), 1)
                self.assertEqual(html.count("/assets/template-manager.js"), 1)
                self.assertEqual(html.count("data-appearance-slot"), 1)
                self.assertIn("portal-heading-copy", html)
                self.assertIn("portal-heading-actions", html)
        manager = (SITE / "assets/template-manager.js").read_text(encoding="utf-8")
        self.assertIn('document.querySelector("[data-appearance-slot]")', manager)
        self.assertIn("if(appearanceSlot)appearanceSlot.append(bar)", manager)

    def test_compact_heading_preserves_status_feedback(self):
        for page in ("live.html", "settings.html", "scheduler.html"):
            with self.subTest(page=page):
                html = (SITE / page).read_text(encoding="utf-8")
                self.assertEqual(html.count('id="status"'), 1)
                self.assertIn('role="status" aria-live="polite"', html)
        css = (SITE / "assets/portal-heading.css").read_text(encoding="utf-8")
        self.assertIn(".portal-heading:has(.appearance-options:not([hidden]))", css)
        self.assertIn("@media (max-width: 780px)", css)

    def test_all_templates_and_persistence(self):
        js = (SITE / "assets/template-manager.js").read_text(encoding="utf-8")
        css = (SITE / "assets/templates.css").read_text(encoding="utf-8")
        for name in ("classic", "professional", "minimal", "energy-flow", "compact", "glass", "industrial", "premium", "eco", "cyber", "bento", "nordic", "material", "ocean", "sunset", "monochrome", "retro", "terminal", "editorial", "high-contrast", "deye-original"):
            self.assertIn('["' + name + '",', js)
            if name == "deye-original":
                # Deye flow is shared by every design; its selector is no longer theme-specific.
                self.assertIn("[data-choice=deye-original]", css.replace(chr(34), ""))
            elif name != "classic":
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

    def test_explicit_sensor_group_controls(self):
        live = (SITE / "live.html").read_text(encoding="utf-8")
        for token in ('id="expandGroups"', 'id="collapseGroups"', 'setAllGroups(true)', 'setAllGroups(false)', 'sectionState.set(cat.id+"-"+group.id,expand)', 'Розгорнути все', 'Згорнути все'):
            self.assertIn(token, live)

    def test_shared_language_controls(self):
        js = (SITE / "assets/template-manager.js").read_text(encoding="utf-8")
        for token in ('solar-site-language', 'solarLanguagePreference', 'solar-language-change', '"UA"', '"EN"'):
            self.assertIn(token, js)
        for page in ("index.html", "live.html"):
            html = (SITE / page).read_text(encoding="utf-8")
            self.assertIn("window.solarLanguagePreference()", html)
            self.assertIn('addEventListener("solar-language-change"', html)

    def test_battery_direction_contract(self):
        live = (SITE / "live.html").read_text(encoding="utf-8")
        for token in ('function batteryDirection(row)', '!hasReading(row)||!fresh(row)', 'W:0.001,kW:1,MW:1000', 'kw>0.02?"discharging":kw< -0.02?"charging":"idle"', 'updateBatteryDirection(m.battery)', 'updateBatteryDirection(null)', 'Заряджання', 'Розряджання'):
            self.assertIn(token, live)

    def test_old_flow_restored_and_deye_remains_selectable(self):
        live = (SITE / "live.html").read_text(encoding="utf-8")
        css = (SITE / "assets/templates.css").read_text(encoding="utf-8")
        manager = (SITE / "assets/template-manager.js").read_text(encoding="utf-8")
        self.assertIn('<div class="flow">', live)
        self.assertIn('class="deye-original-flow"', live)
        self.assertIn('updateDeye(m)', live)
        self.assertIn('id="deyeSolarLink"', live)
        self.assertIn('id="deyeBatteryLink"', live)
        self.assertIn('["deye-original","Deye Original","Оригінальний Deye"]', manager)
        self.assertNotIn('class="energy-network"', live)
        self.assertNotIn('function updateNetwork(', live)
        self.assertNotIn('.energy-network', css)

    def test_deye_flow_visible_across_all_themes(self):
        css = (SITE / "assets/templates.css").read_text(encoding="utf-8")
        self.assertIn(".deye-original-flow{display:block;", css)
        self.assertIn(".panel > .flow{display:none!important}", css)
        self.assertNotIn(".deye-original-flow{display:none;", css)

    def test_energy_overview_and_collapsed_details(self):
        live = (SITE / "live.html").read_text(encoding="utf-8")
        self.assertIn('id="energyOverview"', live)
        self.assertIn('<details id="detailedMeasurements" class="sensor-group">', live)
        self.assertIn('function renderOverview()', live)
        self.assertIn('renderOverview();', live)
        self.assertIn('renderGroup(records,group,key,false)', live)
        for entity in ('sensor.inverter_today_production', 'sensor.inverter_load_l1_voltage', 'sensor.inverter_battery_3_mos_temperature', 'sensor.garazh_temperatura_ofis_humidity'):
            self.assertIn(entity, live)
