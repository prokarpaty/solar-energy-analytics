"""Bilingual installation and report profile configuration."""

import math
import re
import yaml

from pathlib import Path


def configure_profile(template, lang="en", ask=input, show=print):
    uk = lang == "uk"

    def tr(en, ua):
        return ua if uk else en

    def field(en, ua, default=None):
        label = tr(en, ua)
        suffix = f" [{default}]" if default is not None else ""
        return ask(f"{label}{suffix}: ").strip() or default

    def number(en, ua, integer=False, default=None):
        while True:
            value = field(en, ua, default)

            if value is None:
                return None

            try:
                text = str(value)
                result = int(text) if integer else float(
                    text.replace(",", ".")
                )

                if not math.isfinite(result) or result <= 0:
                    raise ValueError

                return result

            except (ValueError, OverflowError):
                show(tr(
                    "Enter a positive number or leave blank.",
                    "Введіть додатне число або залиште поле порожнім."
                ))

    def boolean(en, ua, default=True):
        while True:
            value = field(
                en, ua, "Y" if default else "N"
            ).lower()

            if value in ("y", "yes", "т", "так"):
                return True

            if value in ("n", "no", "н", "ні"):
                return False

            show(tr("Enter Y or N.", "Введіть Y або N."))

    def color(en, ua, default):
        while True:
            value = field(en, ua, default)

            if re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                return value

            show(tr(
                "Use a hexadecimal color, e.g. #10233d.",
                "Використовуйте HEX-колір, наприклад #10233d."
            ))

    profile = yaml.safe_load(
        Path(template).read_text(encoding="utf-8")
    )

    show("\n" + tr(
        "=== Installation information ===",
        "=== Інформація про установку ==="
    ))

    installation = profile["installation"]

    installation["name"] = field(
        "Installation name",
        "Назва установки",
        tr("Home Solar Installation", "Домашня сонячна станція")
    )

    installation["location"] = field(
        "Location (optional)", "Місцезнаходження (необов'язково)"
    ) or ""

    installation["description"] = field(
        "Description (optional)", "Опис (необов'язково)"
    ) or ""

    show("\n" + tr(
        "=== Equipment specifications ===",
        "=== Характеристики обладнання ==="
    ))

    equipment = profile["equipment"]

    equipment["inverter"]["manufacturer"] = field(
        "Inverter manufacturer", "Виробник інвертора",
        equipment["inverter"].get("manufacturer") or "Deye"
    )
    equipment["inverter"]["rated_power_kw"] = number(
        "Inverter rated power in kW (optional)",
        "Потужність інвертора в кВт (необов'язково)"
    )
    equipment["solar"]["installed_capacity_kwp"] = number(
        "Solar panel system capacity in kWp (optional)",
        "Потужність сонячних панелей у кВт·пік (необов'язково)"
    )
    equipment["battery"]["nominal_capacity_kwh"] = number(
        "Battery capacity in kWh (optional)",
        "Ємність акумуляторів у кВт·год (необов'язково)"
    )
    equipment["battery"]["manufacturer"] = field(
        "Battery manufacturer", "Виробник акумуляторів",
        equipment["battery"].get("manufacturer") or "Deye"
    )

    # Technical metadata is optional and can be supplied later by editing
    # config/installation.yaml. A panel count is not needed for reporting.
    equipment["solar"]["panel_count"] = None
    equipment["inverter"]["model"] = None
    equipment["battery"]["model"] = None

    show("\n" + tr(
        "=== Report branding ===",
        "=== Оформлення звітів ==="
    ))

    branding = profile["branding"]

    branding["name"] = field(
        "Report brand name",
        "Назва бренду у звітах",
        branding["name"]
    )

    branding["primary_color"] = color(
        "Primary color",
        "Основний колір",
        branding["primary_color"]
    )

    branding["accent_color"] = color(
        "Accent color",
        "Акцентний колір",
        branding["accent_color"]
    )

    if boolean(
        "Customize report sections?",
        "Налаштувати розділи звітів?",
        False
    ):
        sections = {
            "kpi_summary": ("Key indicators", "Ключові показники"),
            "energy_summary": ("Energy summary", "Енергетичний баланс"),
            "charts": ("Charts", "Графіки"),
            "grid_analysis": ("Grid analysis", "Аналіз мережі"),
            "battery_analysis": ("Battery analysis", "Аналіз АКБ"),
            "temperature_analysis": ("Temperatures", "Температури"),
            "data_quality": ("Data quality", "Якість даних"),
            "conclusions": ("Conclusions", "Висновки")
        }

        for key, (en, ua) in sections.items():
            profile["report"]["sections"][key] = boolean(
                en, ua, profile["report"]["sections"][key]
            )

    return profile
