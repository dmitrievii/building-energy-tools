"""F5 temporal filter display/physical boundary contract."""
import unittest
from datetime import datetime
from copy import deepcopy
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.i18n.filters import filter_text,filter_option,filter_month,filter_summary_text,filter_timestamp
from epw_climate_analyzer.sidebar_layout import remember_filters,restore_filters,FILTER_STORE

class FilterLocalization(unittest.TestCase):
    def test_canonical_state_and_summary(self):
        state={"global_data_range_mode":"Custom","global_time_basis":"Calendar profile",
               "global_months_hourly_source":["Jan","Mar"],"global_hours_hourly_source":(6,18)}
        remember_filters(state)
        original=deepcopy(state[FILTER_STORE])
        spec={"range_mode":"Custom","start":datetime(2024,2,29,6),"end":datetime(2024,3,1,18),"months":(1,3),"hours":tuple(range(6,19))}
        before=deepcopy(spec)
        summaries=[]
        for loc in ("en","de","es","ru","en"):
            set_locale(state,loc)
            restore_filters(state,datetime(2024,1,1),datetime(2024,12,31),[2024])
            summaries.append(filter_summary_text(state,spec))
            for option in ("All available","Year","Custom","Chronological","Calendar profile","Interannual overlay"):
                self.assertTrue(filter_option(state,option))
            self.assertTrue(all(filter_month(state,m) for m in range(1,13)))
            self.assertIn("06–18 h",summaries[-1])
            self.assertEqual(state[FILTER_STORE],original)
            self.assertEqual(spec,before)
        self.assertEqual(summaries[0],summaries[-1])
        self.assertEqual(len(set(summaries)),4)
    def test_all_months_and_source_bounds(self):
        for loc in ("en","de","es","ru"):
            state={};set_locale(state,loc)
            result=filter_summary_text(state,{"months":tuple(range(1,13)),"hours":tuple(range(24))})
            self.assertIn(filter_text(state,"all_months"),result)
            self.assertIn("00–23 h",result)
            self.assertIn("12:30",filter_timestamp(state,datetime(2024,2,29,12,30)))
