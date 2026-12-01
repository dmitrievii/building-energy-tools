"""R2.25 deterministic locale negotiation, persistence handshake and state isolation."""
import unittest
from epw_climate_analyzer.i18n.locale import get_locale, set_locale
from epw_climate_analyzer.i18n.browser_locale import (
    AUTO, PREFERENCE_KEY, BROWSER_KEY, REVISION_KEY, ACK_KEY, automatic_label,
    match_languages, header_locale, preference, initialize_state,
    select_preference, accept_browser,
)


def payload(mode="auto", browser="en", revision=0):
    return {"mode": mode, "browser_locale": browser, "revision": revision}


class BrowserLocaleTests(unittest.TestCase):
    def test_browser_order_and_regions(self):
        for tags, expected in [
            (["de-AT", "en-US"], "de"), (["fr-FR", "es-MX"], "es"),
            (["ru-KZ", "de"], "ru"), (["EN-gb"], "en"), ([], "en"),
            (["ja", "zh"], "en"), ([None, "de-CH"], "de"),
        ]:
            with self.subTest(tags=tags):
                self.assertEqual(match_languages(tags), expected)

    def test_http_quality(self):
        for header, expected in [
            ("fr-FR,es;q=0.8,de;q=0.9", "de"), ("de;q=0,ru;q=0.1", "ru"),
            ("de;q=oops,es;q=0.8", "es"), ("ru;q=2,de;q=0.5", "de"),
            ("es;q=0.5,de;q=0.5", "es"), ("*", "en"), ("", "en"),
        ]:
            with self.subTest(header=header):
                self.assertEqual(header_locale(header), expected)

    def test_saved_preference_over_browser_on_new_session(self):
        for code in ("en", "de", "es", "ru"):
            state = {}
            initialize_state(state, "de-AT")
            self.assertEqual(accept_browser(state, payload(code, "ru")), code)
            self.assertEqual(preference(state), code)

    def test_auto_browser_and_no_state_loss(self):
        token = object()
        state = {"active_climate_file": token, "page": "Temperature"}
        initialize_state(state, "en")
        self.assertEqual(accept_browser(state, payload(AUTO, "es")), "es")
        self.assertEqual(accept_browser(state, payload(AUTO, "de")), "de")
        self.assertEqual(select_preference(state, "ru"), "ru")
        self.assertEqual(accept_browser(state, payload("ru", "de", 1)), "ru")
        self.assertEqual(select_preference(state, AUTO), "de")
        self.assertEqual(accept_browser(state, payload(AUTO, "es", 2)), "es")
        self.assertIs(state["active_climate_file"], token)
        self.assertEqual(state["page"], "Temperature")

    def test_stale_hydration_cannot_override_user(self):
        state = {}
        initialize_state(state)
        select_preference(state, "es")
        self.assertEqual(accept_browser(state, payload("ru", "de")), "es")
        self.assertNotIn(ACK_KEY, state)
        self.assertEqual(accept_browser(state, payload("es", "de", 1)), "es")
        self.assertEqual(state[ACK_KEY], 1)

    def test_invalid_payload_and_session_isolation(self):
        a, b = {}, {}
        initialize_state(a, "de")
        initialize_state(b, "ru")
        for value in (None, {}, payload("bad"), payload(browser="bad"), payload(revision=True)):
            self.assertEqual(accept_browser(a, value), "de")
        select_preference(a, "es")
        self.assertEqual(get_locale(b), "ru")
        self.assertEqual(preference(b), AUTO)
        with self.assertRaises(ValueError):
            select_preference(a, "fr")

    def test_legacy_and_auto_labels(self):
        state = {}
        set_locale(state, "ru")
        self.assertEqual(initialize_state(state, "de"), "ru")
        for code in ("en", "de", "es", "ru"):
            self.assertTrue(automatic_label(code))


if __name__ == "__main__":
    unittest.main()
