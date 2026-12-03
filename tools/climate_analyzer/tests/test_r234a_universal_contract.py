"""R2.34A isolated contract tests; no network, UI or scientific-stack mutation."""
from datetime import date, datetime, time, timedelta, timezone
import unittest

from epw_climate_analyzer.temporal_contract import (
    Resolution, RESOLUTIONS, calendar_bounds, ObservationTime, BoundsEvidence, ReferenceRole,
)
from epw_climate_analyzer.provider_contract import (
    CollectionKey, StationKey, Station, Variable, Coverage, Evidence, Statistic,
    ObservationRequest, ProviderRegistry,
)

UTC = timezone.utc
START = datetime(2024, 1, 1, tzinfo=UTC)
END = datetime(2024, 2, 1, tzinfo=UTC)


class TemporalContractTests(unittest.TestCase):
    def test_calendar_month_lengths(self):
        for year, month, days in [(2023,2,28),(2024,2,29),(2024,4,30),(2024,12,31)]:
            with self.subTest(year=year,month=month):
                a,b=calendar_bounds(Resolution.MONTHLY,date(year,month,1),timezone_name="UTC")
                self.assertEqual(b-a,timedelta(days=days))
        self.assertIsNone(RESOLUTIONS[Resolution.MONTHLY].fixed_minutes)

    def test_calendar_year_lengths(self):
        for year,days in [(1900,365),(2000,366),(2023,365),(2024,366)]:
            a,b=calendar_bounds(Resolution.ANNUAL,date(year,1,1),timezone_name="UTC")
            self.assertEqual(b-a,timedelta(days=days))

    def test_civil_day_dst_and_provider_boundary(self):
        for day,hours in [(date(2024,3,31),23),(date(2024,10,27),25)]:
            a,b=calendar_bounds(Resolution.DAILY,day,timezone_name="Europe/Vienna")
            self.assertEqual(b-a,timedelta(hours=hours))
        a,b=calendar_bounds(Resolution.DAILY,date(2024,1,1),timezone_name="UTC",boundary_clock=time(6))
        self.assertEqual(a.hour,6)
        self.assertEqual(b-a,timedelta(hours=24))

    def test_invalid_calendar_anchor_and_ambiguous_clock(self):
        with self.assertRaises(ValueError):
            calendar_bounds(Resolution.MONTHLY,date(2024,1,2),timezone_name="UTC")
        with self.assertRaises(ValueError):
            calendar_bounds(Resolution.ANNUAL,date(2024,2,1),timezone_name="UTC")
        for day in [date(2024,3,31),date(2024,10,27)]:
            with self.assertRaises(ValueError):
                calendar_bounds(Resolution.DAILY,day,timezone_name="Europe/Vienna",boundary_clock=time(2,30))

    def test_reference_only_does_not_infer_bounds(self):
        t=ObservationTime(Resolution.HOURLY,"2024010112:43",START+timedelta(hours=12,minutes=43),
                          ReferenceRole.PROVIDER_REFERENCE)
        self.assertIsNone(t.duration_seconds)
        self.assertIsNone(t.start_utc)
        unknown=ObservationTime(Resolution.HOURLY,"1999010112",None)
        self.assertIsNone(unknown.reference_utc)

    def test_documented_bounds_and_duration(self):
        t=ObservationTime(Resolution.MONTHLY,"2024-01",END,ReferenceRole.END,
                          START,END,BoundsEvidence.DOCUMENTED,"fixture source convention")
        self.assertEqual(t.duration_seconds,31*86400)
        with self.assertRaises(ValueError):
            ObservationTime(Resolution.MONTHLY,"2024-01",END,ReferenceRole.END,START,END)
        with self.assertRaises(ValueError):
            ObservationTime(Resolution.HOURLY,"label",END,ReferenceRole.END,
                            START,END,BoundsEvidence.EXPLICIT,"fixture")
        with self.assertRaises(ValueError):
            ObservationTime(Resolution.MONTHLY,"label",START,ReferenceRole.END,
                            START,END,BoundsEvidence.EXPLICIT,"fixture")
        with self.assertRaises(ValueError):
            ObservationTime(Resolution.HOURLY,"label",datetime(2024,1,1))

    def test_registry_is_immutable(self):
        with self.assertRaises(TypeError):
            RESOLUTIONS[Resolution.MONTHLY]=None


class FixtureAdapter:
    """Synthetic identity/routing fixture; no real source is claimed admitted."""
    def __init__(self, provider):
        self.provider_id=provider
        self.key=CollectionKey(provider,"monthly",Resolution.MONTHLY)
        self.calls=[]
        self.receipt=object()

    def collections(self):
        return [self.key]

    def stations(self, collection):
        return [Station(StationKey(collection,"00044"),"Fixture",48,15)]

    def variables(self, station):
        return [Variable("T","degC",Statistic.MEAN,ReferenceRole.PROVIDER_REFERENCE,
                         "dry_bulb_temperature_c","synthetic fixture")]

    def coverage(self, station):
        return []

    def estimate_records(self, request):
        return 1

    def fetch(self, request):
        self.calls.append(request)
        return self.receipt


class ProviderContractTests(unittest.TestCase):
    def test_identity_and_explicit_admission(self):
        reg=ProviderRegistry()
        a,b=FixtureAdapter("a"),FixtureAdapter("b")
        reg.register(a)
        reg.register(b)
        self.assertEqual(reg.collections(),())
        self.assertEqual(len(reg.collections(admitted_only=False)),2)
        req=ObservationRequest(StationKey(a.key,"00044"),("T",),START,END)
        with self.assertRaises(PermissionError):
            reg.fetch(req)
        reg.admit(a.key)
        self.assertIs(reg.fetch(req),a.receipt)
        self.assertEqual(a.calls,[req])
        self.assertEqual(b.calls,[])
        with self.assertRaises(PermissionError):
            reg.fetch(ObservationRequest(StationKey(b.key,"00044"),("T",),START,END))
        self.assertEqual(req.station.native_id,"00044")

    def test_duplicate_provider_and_unknown_station_variable(self):
        reg=ProviderRegistry()
        a=FixtureAdapter("a")
        reg.register(a)
        with self.assertRaises(ValueError):
            reg.register(FixtureAdapter("a"))
        reg.admit(a.key)
        for native_id,variables in [("00045",("T",)),("00044",("unknown",))]:
            with self.assertRaises(ValueError):
                reg.fetch(ObservationRequest(StationKey(a.key,native_id),variables,START,END))
        self.assertEqual(a.calls,[])

    def test_metadata_does_not_imply_observation_coverage(self):
        station=StationKey(CollectionKey("a","monthly",Resolution.MONTHLY),"00044")
        archive=Coverage(station,None,START,END,Evidence.ARCHIVE,"fixture")
        self.assertIsNone(archive.fraction)
        with self.assertRaises(ValueError):
            Coverage(station,"T",START,END,Evidence.ARCHIVE,"fixture",1,1)
        with self.assertRaises(ValueError):
            Coverage(station,None,START,END,Evidence.PARAMETER,"fixture")
        partial=Coverage(station,"T",START,END,Evidence.OBSERVED,"fixture",8,10)
        self.assertEqual(partial.fraction,.8)
        with self.assertRaises(ValueError):
            Coverage(station,"T",START,END,Evidence.OBSERVED,"fixture",11,10)

    def test_scientific_variable_mapping_needs_evidence(self):
        with self.assertRaises(ValueError):
            Variable("T","degC",Statistic.MEAN,ReferenceRole.UNKNOWN,"dry_bulb_temperature_c")
        native=Variable("X","mm",Statistic.PROVIDER_DEFINED,ReferenceRole.UNKNOWN)
        self.assertIsNone(native.canonical_id)

    def test_duplicate_and_invalid_request(self):
        station=StationKey(CollectionKey("a","monthly",Resolution.MONTHLY),"00044")
        with self.assertRaises(ValueError):
            ObservationRequest(station,("T","T"),START,END)
        with self.assertRaises(ValueError):
            ObservationRequest(station,("T",),END,START)


if __name__ == "__main__":
    unittest.main()
