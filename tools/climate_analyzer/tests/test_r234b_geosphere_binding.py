"""R2.34B deterministic parity fixtures; real legacy numerical builders.

Only network transport is substituted. No provider data or live qualification
is asserted by these tests.
"""
from datetime import datetime, timezone, timedelta
import unittest
from unittest.mock import patch

import pandas as pd

from epw_climate_analyzer import geosphere as geo, geosphere_monthly as monthly
from epw_climate_analyzer.geosphere_provider import GeoSphereAdapter, COLLECTIONS
from epw_climate_analyzer.provider_contract import (
    StationKey, ObservationRequest, ProviderRegistry, Evidence,
)
from epw_climate_analyzer.temporal_contract import Resolution
from epw_climate_analyzer.geosphere_query_parameters import strict_provider_parameters_with_quality_flags
from epw_climate_analyzer.source_parity_longterm_hotfix import trim_empty_measured_edges
from epw_climate_analyzer.source_parity_monthly_canonical import monthly_analysis_frame

UTC = timezone.utc


def metadata(resource):
    names = ({"tl_mittel":"°C","rr":"mm","tl_mittel_flag":"code"}
             if resource == monthly.MONTHLY_RESOURCE_ID else
             {"tl":"°C","cglo":"W/m²","p":"hPa","tl_flag":"code"})
    return {"stations":[{"id":"00044","name":"Fixture station","lat":47.1,"lon":15.4,
                         "valid_from":"1990-01-01","valid_to":"2024-12-31","has_global_radiation":True}],
            "parameters":[{"name":n,"long_name":n,"unit":u} for n,u in names.items()]}


class GeoSphereBindingTests(unittest.TestCase):
    def setUp(self):
        # Resource overlay and monthly registration are existing process-global
        # compatibility functions. Restore original definitions after fixtures.
        self.saved = dict(geo.GEOSPHERE_RESOURCES)
        self.addCleanup(self.restore_resources)
        self.adapter = GeoSphereAdapter(metadata_loader=lambda *,resource_id,timeout_s: metadata(resource_id))
        self.registry = ProviderRegistry()
        self.registry.register(self.adapter)

    def restore_resources(self):
        geo.GEOSPHERE_RESOURCES.clear()
        geo.GEOSPHERE_RESOURCES.update(self.saved)

    def request(self, key, variables, flags=()):
        start = datetime(2024,1,1,tzinfo=UTC)
        end = datetime(2024,4,1,tzinfo=UTC) if key.resolution == Resolution.MONTHLY else start+timedelta(hours=3)
        return ObservationRequest(StationKey(key,"00044"),variables,start,end,flags)

    def test_explicit_admission_and_collection_identity(self):
        self.assertEqual(len(self.registry.collections(admitted_only=False)),3)
        self.assertEqual(self.registry.collections(),())
        with self.assertRaises(PermissionError):
            self.registry.fetch_bound(self.request(COLLECTIONS[0],("tl",)))
        self.registry.admit(COLLECTIONS[0])
        self.assertEqual(self.registry.collections(),(COLLECTIONS[0],))
        self.assertNotEqual(self.adapter.stations(COLLECTIONS[0])[0].key,
                            self.adapter.stations(COLLECTIONS[1])[0].key)

    def test_fixed_native_numeric_parity_and_flags(self):
        for key in COLLECTIONS[:2]:
            with self.subTest(resolution=key.resolution):
                req = self.request(key,("tl","cglo","p"),("tl_flag",))
                self.registry.admit(key)
                freq = "10min" if key.resolution == Resolution.TEN_MINUTE else "h"
                idx = pd.date_range(req.start_utc,periods=3,freq=freq,name="timestamp")
                native = pd.DataFrame({"tl":[float("nan"),10.,12.],
                    "cglo":[float("nan"),360.,600.],"p":[float("nan"),990.,995.],
                    "tl_flag":[float("nan"),10.,10.]},index=idx)
                def transport(**kwargs):
                    self.assertEqual(kwargs["resource_id"],key.collection)
                    self.assertEqual(set(kwargs["provider_parameters"]),{"tl","cglo","p","tl_flag"})
                    self.assertEqual(pd.Timestamp(kwargs["end"]),pd.Timestamp(req.end_utc)-pd.Timedelta(minutes=1))
                    return native.copy(),("fixture://fixed",)
                with patch.object(geo,"fetch_station_provider_frame",side_effect=transport), \
                     patch.object(geo,"provider_parameters_with_quality_flags",
                                  side_effect=strict_provider_parameters_with_quality_flags):
                    legacy = geo.fetch_station_dataset(
                        station=geo.parse_stations(metadata(key.collection))[0],
                        resource_id=key.collection,metadata=metadata(key.collection),
                        start=pd.Timestamp(req.start_utc),end=pd.Timestamp(req.end_utc)-pd.Timedelta(minutes=1),
                        canonical_variables=("dry_bulb_temperature_c","global_horizontal_radiation_wh_m2",
                                             "atmospheric_station_pressure_pa"))
                    legacy = trim_empty_measured_edges(legacy)
                    bound = self.registry.fetch_bound(req)
                pd.testing.assert_frame_equal(bound.dataset.data,legacy.data,check_exact=True)
                self.assertEqual(bound.dataset.data.attrs,legacy.data.attrs)
                self.assertEqual(bound.dataset.temporal,legacy.temporal)
                self.assertEqual(bound.dataset.location,legacy.location)
                self.assertEqual(bound.dataset.provenance.source_reference,legacy.provenance.source_reference)
                expected = 60. if key.resolution == Resolution.TEN_MINUTE else 360.
                self.assertEqual(bound.dataset.data["global_horizontal_radiation_wh_m2"].iloc[0],expected)
                self.assertEqual(bound.dataset.data["atmospheric_station_pressure_pa"].iloc[0],99000.)
                self.assertEqual(bound.dataset.data.attrs["canonical_trimmed_empty_edge_rows"],1)
                self.assertFalse(bound.measurement_bounds_known)
                self.assertEqual(self.adapter.estimate_records(req),18 if freq=="10min" else 3)
                self.assertEqual(self.adapter.estimate_datapoints(req),4*self.adapter.estimate_records(req))

    def test_monthly_native_and_analysis_alias_parity(self):
        key=COLLECTIONS[2]
        req=self.request(key,("tl_mittel","rr"),("tl_mittel_flag",))
        self.registry.admit(key)
        index=pd.date_range(req.start_utc,periods=3,freq="MS",name="timestamp")
        native=pd.DataFrame({"tl_mittel":[1.,float("nan"),7.],
                             "rr":[42.,float("nan"),80.],"tl_mittel_flag":[10.,float("nan"),10.]},index=index)
        def transport(**kwargs):
            self.assertEqual(tuple(kwargs["provider_parameters"]),("tl_mittel","rr","tl_mittel_flag"))
            return native.copy(),("fixture://monthly",)
        with patch.object(monthly,"fetch_monthly_provider_frame",side_effect=transport):
            legacy=monthly.fetch_monthly_dataset(
                station=geo.parse_stations(metadata(key.collection))[0],
                start=pd.Timestamp(req.start_utc),end=pd.Timestamp(req.end_utc)-pd.Timedelta(minutes=1),
                metadata=metadata(key.collection),provider_parameters=req.variable_ids,
                selected_flag_names=req.quality_flag_ids)
            bound=self.registry.fetch_bound(req)
        pd.testing.assert_frame_equal(bound.dataset.data,legacy.data,check_exact=True)
        self.assertEqual(bound.dataset.data.attrs,legacy.data.attrs)
        pd.testing.assert_frame_equal(monthly_analysis_frame(bound.dataset),monthly_analysis_frame(legacy),check_exact=True)
        self.assertTrue(pd.isna(bound.dataset.data["rr"].iloc[1]))
        a,b=bound.calendar_label_bounds(index[1])
        self.assertEqual(b-a,timedelta(days=29))
        self.assertFalse(bound.measurement_bounds_known)
        self.assertEqual(self.adapter.estimate_records(req),3)
        self.assertEqual(self.adapter.estimate_datapoints(req),9)

    def test_unmatched_flags_and_partial_calendar_request_refused(self):
        key=COLLECTIONS[2]
        req=self.request(key,("tl_mittel",),("rr_flag",))
        with self.assertRaises(ValueError):
            self.adapter.estimate_datapoints(req)
        partial=ObservationRequest(req.station,("tl_mittel",),
                                   datetime(2024,1,15,tzinfo=UTC),datetime(2024,2,1,tzinfo=UTC))
        with self.assertRaises(ValueError):
            self.adapter.estimate_records(partial)

    def test_catalogue_evidence_does_not_invent_variable_dates(self):
        rows=self.adapter.coverage(StationKey(COLLECTIONS[0],"00044"))
        self.assertTrue(rows)
        self.assertTrue(all(r.start_utc is None and r.end_utc is None and r.fraction is None for r in rows))
        self.assertEqual(next(r for r in rows if r.variable_id=="cglo").evidence,Evidence.STATION)
        self.assertEqual(next(r for r in rows if r.variable_id=="tl").evidence,Evidence.RESOURCE)


if __name__ == "__main__":
    unittest.main()
