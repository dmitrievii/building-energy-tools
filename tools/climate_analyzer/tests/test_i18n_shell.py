"""R2.23 C: frozen English text, canonical identity and session-local shell."""
import unittest
from epw_climate_analyzer.i18n import tr, get_locale
from epw_climate_analyzer.i18n.ui import (
    LANGUAGE_WIDGET_KEY, LANGUAGE_NAMES, GROUP_MESSAGES, PAGE_MESSAGES,
    SOURCE_MESSAGES, render_language_selector, group_label, page_label, source_label,
)
from epw_climate_analyzer import sidebar_layout, ui_contract, about_content


class FakeSidebar:
    def __init__(self, selection):
        self.selection = selection
        self.captions = []
        self.buttons = {}
        self.trigger = None
        self.heading = None
    def container(self, **kwargs):
        self.container_key = kwargs["key"]
        return self
    def columns(self, *args, **kwargs):
        return self, self
    def markdown(self, text):
        self.heading = text
    def popover(self, label, **kwargs):
        self.trigger = label
        return self
    def button(self, label, **kwargs):
        self.buttons[kwargs["key"]] = label
        if kwargs["key"] == "_ige_i18n_choose_" + self.selection:
            kwargs["on_click"](*kwargs["args"])
    def caption(self, text):
        self.captions.append(text)


class FakeApp:
    def __init__(self, selection, state=None):
        self.session_state = {} if state is None else state
        self.sidebar = FakeSidebar(selection)


class ShellTests(unittest.TestCase):
    def test_exact_frozen_english_copy(self):
        for key, value in {
            "app.tagline": ui_contract.APP_TAGLINE, "app.intro": ui_contract.APP_INTRO,
            "about.content": about_content.ABOUT_MARKDOWN,
            "about.engineering": ui_contract.APP_ENGINEERING_DISCLAIMER,
            "about.independence": ui_contract.APP_INDEPENDENCE_NOTICE,
        }.items():
            self.assertEqual(tr(key, locale="en"), value)
        for group, members in sidebar_layout.GROUPS:
            self.assertEqual(group_label(group, "en"), group)
            if group in sidebar_layout.EXPANDABLE:
                for page in members:
                    self.assertEqual(page_label(page, "en"), sidebar_layout.short_label(page))
        # The provider-specific internal source key stays stable for persisted
        # sessions; the public English label is intentionally provider-neutral.
        self.assertIn("GeoSphere Austria", SOURCE_MESSAGES)
        self.assertEqual(SOURCE_MESSAGES["GeoSphere Austria"], "source.mode.geosphere")
        for mode in SOURCE_MESSAGES:
            expected = "Measured Climate" if mode == "GeoSphere Austria" else mode
            self.assertEqual(source_label(mode, "en"), expected)
        for lang in LANGUAGE_NAMES:
            self.assertEqual(source_label("GeoSphere Austria", lang),
                             tr("source.mode.geosphere", locale=lang))
        self.assertEqual(tr("report.sidebar_count", locale="en", count=1), "Report · 1 saved diagrams")

    def test_complete_canonical_navigation_mapping(self):
        self.assertEqual(set(PAGE_MESSAGES), set(ui_contract.NAVIGATION_PAGES))
        self.assertEqual(set(GROUP_MESSAGES), {g for g, _ in sidebar_layout.GROUPS})
        for lang in LANGUAGE_NAMES:
            for page in PAGE_MESSAGES:
                self.assertTrue(page_label(page, lang))
                self.assertTrue(sidebar_layout.page_button_key(page).startswith("_r220_page_"))

    def test_language_selection_only_changes_locale_fields(self):
        state = {ui_contract.NAVIGATION_KEY: "Temperature", "climate_source_mode": "Upload EPW",
                 "_p6_report_items": [object()], "active_climate_file": object()}
        original = dict(state)
        a = FakeApp("de", state)
        self.assertEqual(render_language_selector(a), "de")
        self.assertEqual(get_locale(state), "de")
        self.assertEqual(state[LANGUAGE_WIDGET_KEY], "de")
        self.assertEqual(a.sidebar.container_key, "_ige_language_header")
        self.assertEqual(a.sidebar.trigger, "EN")
        self.assertEqual(a.sidebar.heading, "### Climate Analyzer")
        self.assertEqual(a.sidebar.buttons["_ige_i18n_choose_ru"], "Русский")
        again = FakeApp("de", state)
        self.assertEqual(render_language_selector(again), "de")
        self.assertEqual(again.sidebar.trigger, "DE")
        self.assertTrue(again.sidebar.buttons["_ige_i18n_choose_de"].endswith(" ✓"))
        self.assertEqual(len(again.sidebar.buttons), len(LANGUAGE_NAMES) + 1)
        self.assertEqual(again.sidebar.buttons["_ige_i18n_choose_auto"], "Automatisch (Browsersprache)")
        self.assertFalse(a.sidebar.captions)
        self.assertFalse(again.sidebar.captions)
        for code in LANGUAGE_NAMES:
            sample = FakeApp(code)
            self.assertEqual(render_language_selector(sample), code)
            self.assertFalse(sample.sidebar.captions, code)
        for key, value in original.items():
            self.assertIs(state[key], value)
        b = FakeApp("en")
        self.assertEqual(render_language_selector(b), "en")
        self.assertFalse(b.sidebar.captions)
        self.assertEqual(get_locale(a.session_state), "de")
        self.assertEqual(get_locale({}), "en")

    def test_canonical_page_callback_is_not_translated(self):
        state = {}
        sidebar_layout.select_page(state, "Temperature")
        self.assertEqual(state[ui_contract.NAVIGATION_KEY], "Temperature")
        self.assertEqual(page_label(state[ui_contract.NAVIGATION_KEY], "ru"), "Температура")


if __name__ == "__main__":
    unittest.main()
