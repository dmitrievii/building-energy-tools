"""R2.23 B: standalone catalogs, strict contracts and session/worker isolation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime
from decimal import Decimal
import locale as system_locale
from pathlib import Path
import tempfile
import unittest

from epw_climate_analyzer.i18n import (
    DEFAULT_LOCALE, LOCALE_STATE_KEY, SUPPORTED_LOCALES, get_locale, set_locale,
    Translator, get_translator, tr, format_number, format_date, format_datetime,
)
from epw_climate_analyzer.i18n.glossary import scientific_glossary, quantity_label
from epw_climate_analyzer.i18n.translator import plural_category
from epw_climate_analyzer.i18n.validation import load_json, template_fields


class CatalogTests(unittest.TestCase):
    def test_all_seed_catalogs_complete(self):
        counts = []
        for lang in SUPPORTED_LOCALES:
            t = get_translator(lang)
            self.assertFalse(t.missing_keys)
            counts.append(len(t.catalog))
            for key, spec in t.schema.items():
                if not spec["fields"]:
                    self.assertTrue(t.render(key))
        self.assertEqual(len(set(counts)), 1)
        self.assertGreaterEqual(counts[0], 60)

    def test_english_sidebar_seed_matches_frozen_labels(self):
        from epw_climate_analyzer.sidebar_layout import short_label
        mapping = {"Temperature": "temperature", "Humidity and Psychrometrics": "humidity",
                   "Solar and Radiation": "solar", "Wind and Ventilation": "wind",
                   "Sky and Daylight": "sky", "Precipitation and Snow": "precipitation",
                   "Time Series and Overlay": "time_series", "Climate Anomalies": "anomalies",
                   "Compare Climates": "compare", "Data Quality": "quality",
                   "Natural Ventilation": "ventilation", "Shading analysis": "shading",
                   "HVAC and Passive Design": "hvac", "Outdoor Thermal Comfort": "comfort"}
        for page, suffix in mapping.items():
            self.assertEqual(tr("nav." + suffix, locale="en"), short_label(page))

    def test_strict_keys_and_parameters(self):
        with self.assertRaises(KeyError):
            tr("unknown.key", locale="de")
        with self.assertRaises(ValueError):
            tr("finding.example.temperature_mean", locale="en", value=12)
        with self.assertRaises(TypeError):
            tr("finding.example.temperature_mean", locale="en", value="12", unit="°C")
        with self.assertRaises(ValueError):
            tr("nav.temperature", locale="xx")
        with self.assertRaises(ValueError):
            tr("nav.temperature", locale="en", extra=1)

    def test_display_numbers_and_dates(self):
        self.assertEqual(format_number(1234.5, locale="en", grouping=True), "1,234.5")
        self.assertEqual(format_number(1234.5, locale="de", grouping=True), "1.234,5")
        self.assertEqual(format_number(1234.5, locale="es", grouping=True), "1.234,5")
        self.assertEqual(format_number(1234.5, locale="ru", grouping=True), "1\u202f234,5")
        self.assertEqual(format_date(date(2024, 2, 29), locale="de"), "29.02.2024")
        self.assertEqual(format_datetime(datetime(2024, 7, 25, 12), locale="en"), "25.07 at 12:00")
        self.assertEqual(format_datetime(datetime(2024, 7, 25, 12), locale="ru"), "25.07 в 12:00")
        with self.assertRaises(ValueError):
            format_number(float("nan"), locale="en")
        with self.assertRaises(TypeError):
            format_number(True, locale="en")

    def test_plural_rules(self):
        for n, category in ((0,"many"),(1,"one"),(2,"few"),(4,"few"),(5,"many"),
                            (11,"many"),(12,"many"),(14,"many"),(21,"one"),(22,"few"),(25,"many"),(101,"one")):
            self.assertEqual(plural_category(n, "ru"), category)
        self.assertEqual(plural_category(Decimal("1.5"), "ru"), "other")
        self.assertEqual(plural_category(Decimal("1.0"), "ru"), "other")
        self.assertEqual(tr("report.example.diagram_count", locale="ru", count=22), "22 сохранённые диаграммы")
        self.assertEqual(tr("report.example.diagram_count", locale="en", count=1), "1 saved diagram")
        self.assertEqual(tr("report.example.diagram_count", locale="en", count=0), "0 saved diagrams")
        for value in (True, -1, Decimal("NaN"), 1.0):
            with self.assertRaises((ValueError, TypeError)):
                plural_category(value, "ru")

    def test_catalog_fallback_is_explicit_and_whole_message(self):
        schema = {"example.mean": {"kind":"text","fields":{"value":"number"},"status":"example_only"}}
        english = {"example.mean": "Mean: {value}"}
        with self.assertRaises(ValueError):
            Translator("de", schema, {}, english)
        t = Translator("de", schema, {}, english, allow_fallback=True)
        self.assertEqual(t.missing_keys, ("example.mean",))
        self.assertEqual(t.render("example.mean", value=1.5), "Mean: 1.5")
        with self.assertRaises(KeyError):
            t.render("example.unknown")
        with self.assertRaises(ValueError):
            Translator("de", schema, {"example.mean":"Mittelwert: {wrong}"}, english, True)

    def test_template_and_json_validation(self):
        for invalid in ("{value.__class__}", "{value[0]}", "{value!r}", "{value:.2f}", "{}", "<script>bad</script>"):
            with self.assertRaises(ValueError):
                template_fields(invalid)
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "duplicate.json"
            p.write_text('{"a":1,"a":2}', encoding="utf-8")
            with self.assertRaises(ValueError):
                load_json(p)

    def test_catalog_is_immutable_and_defensive(self):
        t = get_translator("ru")
        with self.assertRaises(TypeError):
            t.catalog["nav.temperature"] = "bad"
        with self.assertRaises(TypeError):
            t.schema["finding.example.temperature_mean"]["fields"]["value"] = "text"
        with self.assertRaises(TypeError):
            t.catalog["report.example.diagram_count"]["one"] = "bad"
        schema = {"test.label":{"kind":"text","fields":{},"status":"draft_review"}}
        source = {"test.label":"Original"}
        t = Translator("en", schema, source, source)
        source["test.label"] = "Mutated"
        self.assertEqual(t.render("test.label"), "Original")

    def test_session_and_thread_isolation(self):
        before = system_locale.setlocale(system_locale.LC_ALL)
        a = {"active_climate_file":"fixture", "filter":42}
        b = {}
        self.assertEqual(get_locale(a), DEFAULT_LOCALE)
        set_locale(a, "de")
        set_locale(b, "ru")
        self.assertEqual(a["filter"], 42)
        self.assertEqual(b, {LOCALE_STATE_KEY:"ru"})
        with self.assertRaises(ValueError):
            set_locale(b, "invalid")
        self.assertEqual(get_locale(b), "ru")
        expected = {lang: tr("finding.example.temperature_mean", locale=lang, value=12.4, unit="°C")
                    for lang in SUPPORTED_LOCALES}
        langs = list(SUPPORTED_LOCALES) * 100
        def render(lang):
            return tr("finding.example.temperature_mean", locale=lang, value=12.4, unit="°C")
        with ThreadPoolExecutor(max_workers=8) as pool:
            self.assertEqual(list(pool.map(render, langs)), [expected[x] for x in langs])
        self.assertEqual(system_locale.setlocale(system_locale.LC_ALL), before)

    def test_scientific_glossary_has_distinct_physical_quantities(self):
        g = scientific_glossary()
        self.assertEqual(g["irradiance"]["unit"], "W/m²")
        self.assertEqual(g["global_horizontal_irradiation"]["unit"], "Wh/m²")
        self.assertEqual(g["humidity_ratio"]["unit"], "g/kg dry air")
        self.assertEqual(g["relative_humidity"]["unit"], "%")
        for ident in g:
            for lang in SUPPORTED_LOCALES:
                self.assertTrue(quantity_label(ident, locale=lang))
        self.assertNotEqual(quantity_label("irradiance", locale="ru"), quantity_label("global_horizontal_irradiation", locale="ru"))


if __name__ == "__main__":
    unittest.main()
