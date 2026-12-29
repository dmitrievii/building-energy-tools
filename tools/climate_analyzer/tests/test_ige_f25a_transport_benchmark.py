import io
import sys
from pathlib import Path
import unittest

import numpy as np
from scipy.io import netcdf_file

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from ige_f25a_transport_benchmark import (
    SPECS, SignalRequest, advertised_aggregate, compare, qualify, spans,
    decode_point_window,
)


def nc(first=2002, last=2003, corrupt=False):
    buf = io.BytesIO()
    with netcdf_file(buf, "w") as ds:
        n = 365*(last-first+1)
        ds.featureType = "timeSeries"
        ds.createDimension("obs", n)
        ds.createDimension("station", 1)
        t = ds.createVariable("time", "d", ("obs",))
        t.units = f"days since {first}-01-01"
        t.calendar = "noleap"
        t[:] = np.arange(n)+.5
        if corrupt:
            t[-1] = t[-2]
        f = ds.createVariable("tas", "f", ("obs",))
        f.units = "K"
        f[:] = 280
        ds.createVariable("latitude", "d", ("station",))[:] = [47.125]
        ds.createVariable("longitude", "d", ("station",))[:] = [15.375]
        ds.createVariable("stationIndex", "i", ("obs",))[:] = 0
        ds.flush()
        return buf.getvalue()


class QualificationTests(unittest.TestCase):
    def setUp(self):
        self.req = SignalRequest(47.1, 15.4)

    def test_request_counts_and_contiguous_spans(self):
        self.assertEqual(len(self.req.jobs), 297)
        self.assertEqual(len(spans(self.req)), 18)
        req = SignalRequest(47.1, 15.4, (2010, 2020), (2040, 2059))
        self.assertEqual(len(spans(req)), 27)

    def test_discovery_does_not_guess_or_admit_unversioned(self):
        prefix = "AMES/NEX/GDDP-CMIP6/CanESM5/historical/r1i1p1f1/tas/"
        raw = f"""<catalog>
          <dataset name="tas annual" urlPath="{prefix}tas_day_CanESM5_historical_r1i1p1f1_gn_2002_v2.0.nc"/>
          <dataset name="all" urlPath="{prefix}all.nc"/>
          <dataset name="all v1" urlPath="{prefix}all_v1.0.nc"/>
          <dataset name="all v2" urlPath="{prefix}all_v2.0.nc"/>
          <dataset name="other" urlPath="{prefix}../bad_v2.0.nc"/>
        </catalog>""".encode()
        self.assertEqual(advertised_aggregate(raw, self.req, "historical", "tas"), [prefix+"all_v2.0.nc"])

    def test_multi_year_decoder_rejects_duplicate_days(self):
        a, months, _ = decode_point_window(nc(), "tas", 2002, 2003, self.req)
        self.assertEqual(len(a), 730)
        self.assertEqual(list(months[[0,364,365,-1]]), [1,12,1,12])
        with self.assertRaisesRegex(ValueError, "MISSING_DUPLICATE"):
            decode_point_window(nc(corrupt=True), "tas", 2002, 2003, self.req)
        with self.assertRaisesRegex(ValueError, "CENSUS"):
            decode_point_window(nc(), "tas", 2002, 2002, self.req)

    def test_exact_equivalence_not_only_monthly_means(self):
        vals = dict(tas=280., tasmin=275., tasmax=285., huss=.01,
                    hurs=50., pr=.00001, rsds=100., rlds=200., sfcWind=4.)
        months = np.repeat(np.arange(1,13), (31,28,31,30,31,30,31,31,30,31,30,31))
        annual = {key: (np.full(365, vals[key[2]]), months,
                        {"grid":[47.125,15.375],"unit":SPECS[key[2]][0]}) for key in self.req.jobs}
        self.assertTrue(compare(self.req, annual, annual)["monthly_signals_exact"])
        changed = dict(annual)
        key = ("historical", 2002, "hurs")
        a,m,p = annual[key]
        a = a.copy()
        a[0] += 1
        a[1] -= 1
        changed[key] = a,m,p
        with self.assertRaisesRegex(ValueError, "DAILY_VALUE_DIFFERENCE"):
            compare(self.req, annual, changed)

    def test_annual_only_catalog_is_rejected_without_data_downloads(self):
        req = self.req
        class CatalogOnly:
            receipts = []
            def fetch(self, url, phase):
                if phase != "catalog":
                    raise AssertionError("Unexpected data download")
                scenario, var = url.split("/")[-4], url.split("/")[-2]
                datasets = []
                for s, y, v in req.jobs:
                    if (s, v) == (scenario, var):
                        name = f"{v}_day_{req.model}_{s}_{req.member}_gn_{y}_v2.0.nc"
                        path = f"AMES/NEX/GDDP-CMIP6/{req.model}/{s}/{req.member}/{v}/{name}"
                        datasets.append(f'<dataset name="{name}" urlPath="{path}"/>')
                self.receipts.append({"phase": phase})
                return ("<catalog>"+"".join(datasets)+"</catalog>").encode()
        report = qualify(req, CatalogOnly())
        self.assertEqual(report["status"], "NO_UNAMBIGUOUS_VERSIONED_AGGREGATION")
        self.assertEqual(len(report["missing"]), 18)
        self.assertEqual(report["attempt_counts"], {"catalog":18,"annual":0,"aggregate":0})

    def test_provider_failure_never_qualifies(self):
        class Offline:
            receipts = []
            def fetch(self, url, phase):
                raise TimeoutError("test")
        self.assertEqual(qualify(self.req, Offline())["status"], "BLOCKED_OR_REJECTED")


if __name__ == "__main__":
    unittest.main()
