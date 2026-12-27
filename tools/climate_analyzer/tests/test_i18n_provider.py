"""F3 presentation contract: independent session locale and canonical request choices."""
import unittest
from epw_climate_analyzer.i18n.provider import provider_text,_MESSAGES
from epw_climate_analyzer.i18n import get_translator,set_locale
class ProviderLocale(unittest.TestCase):
    def test_catalogue_and_isolation(self):
        for loc in ("en","de","es","ru"):
            a={};b={}
            set_locale(a,loc);set_locale(b,"en")
            for canonical,key in _MESSAGES.items():
                self.assertEqual(provider_text(a,canonical),get_translator(loc).catalog[key])
                self.assertEqual(provider_text(b,canonical),get_translator("en").catalog[key])
            for identity in ("klima-v2-1h","SSP245","CanESM5 / r1i1p1f1","ACTIVE_EPW","UPLOAD_EPW","Graz"):
                self.assertEqual(provider_text(a,identity),identity)
    def test_options_are_display_only(self):
        from pathlib import Path
        root=Path(__file__).resolve().parents[1]/"epw_climate_analyzer"
        for name,key in (("engine_ui.py","ige_climate_task"),("engine_ui.py","ige_s2_historical_method"),("future_selected_ui.py","ige_f1_calendar"),("future_selected_ui.py","ige_f1_nasa_source_mode"),("point_interpolation_ui.py","ige_s1_source")):
            s=(root/name).read_text(encoding="utf-8")
            self.assertIn('key="'+key+'", format_func=lambda value: provider_text(st.session_state,value)',s)
