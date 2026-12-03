import unittest
import pandas as pd
import numpy as np
from epw_climate_analyzer.meteoswiss_networks import (
    NETWORKS, item_assets, network_catalogue, load_network_asset, merge_network_frames,
)
from epw_climate_analyzer.meteoswiss_network_science import (
    dictionary_audit, normalize_network_parameter, monthly_anomalies, annual_trend,
)

def asset(n,station="BER",r="m",life="historical"):
    suffix="_"+life if life else ""
    name=f"{n.slug}_{station.lower()}_{r}{suffix}.csv"
    href=f"https://data.geo.admin.ch/{n.collection}/{station.lower()}/{name}"
    item={"id":station.lower(),"collection":n.collection,"assets":{name:{"href":href}}}
    return item_assets(n,item,include_now=True)[0][0]

def native(n,code,res,dates,values,unit,desc):
    raw=pd.DataFrame({code:values},index=pd.to_datetime(dates,utc=True))
    raw.attrs.update(network=n,series_kind=NETWORKS[n].series_kind,station_id="BER",
                     resolution=res,calendar="utc_reference")
    metadata=pd.DataFrame([(code,res,unit,desc)],columns=["parameter","granularity","unit","description"])
    return normalize_network_parameter(raw,code,dictionary_audit(n,metadata),
        {code:[(pd.Timestamp("1800-01-01",tz="UTC"),None)]})

class NetworksTests(unittest.TestCase):
    def test_collection_identity(self):
        stations=pd.DataFrame([dict(station_id="BER",name="Bern",latitude=46.99,longitude=7.46)])
        rows=[]
        for k in ("smn","nbcn","nime"):
            n=NETWORKS[k]
            rows.append(network_catalogue(n,stations,[("BER",(asset(n),),())]))
        c=pd.concat(rows)
        self.assertEqual(len(set(c.station_group_id)),3)
        self.assertEqual(set(c.station_id),{"BER"})

    def test_transport_wrong_network(self):
        n=NETWORKS["nbcn"]; a=asset(n)
        with self.assertRaises(ValueError):
            load_network_asset(NETWORKS["nime"],a,lambda _:b"")
        f=load_network_asset(n,a,lambda _:b"station_abbr;reference_timestamp;ths200m0\nBER;01.01.2020 00:00;0\n")
        self.assertEqual(f.attrs["series_kind"],"homogenized")
        self.assertEqual(f.iloc[0,0],0)

    def test_overlap_conflict_missing_and_network(self):
        n=NETWORKS["nbcn"]; a=asset(n)
        f=load_network_asset(n,a,lambda _:b"station_abbr;reference_timestamp;ths200m0\nBER;01.01.2020 00:00;0\n")
        self.assertEqual(len(merge_network_frames([f,f.copy()])),1)
        g=f.copy(); g.iloc[0,0]=pd.NA
        with self.assertRaises(ValueError): merge_network_frames([f,g])
        g=f.copy(); g.attrs["network"]="smn"
        with self.assertRaises(ValueError): merge_network_frames([f,g])

    def test_hydrological_labels(self):
        n=NETWORKS["tot"]; a=asset(n,"MGR","y","")
        f=load_network_asset(n,a,lambda _:b"station_abbr;reference_timestamp;precip\nMGR;01.10.2020 00:00;1000\n")
        self.assertEqual(f.index[0].month,10)
        self.assertEqual(f.attrs["calendar"],"hydrological_year")
        with self.assertRaises(ValueError): annual_trend(f,start_year=1990,end_year=2020)

    def test_monthly_anomalies(self):
        idx=pd.date_range("1991-01-01","2021-12-01",freq="MS",tz="UTC")
        values=idx.month.to_numpy(dtype=float)+(idx.year==2021)*2
        f=native("nbcn","ths200m0","m",idx,values,"°C","homogeneous monthly mean")
        a=monthly_anomalies(f)
        self.assertTrue((a.anomaly.loc["2021"]==2).all())
        self.assertTrue((a.anomaly.loc["1991":"2020"]==0).all())
        with self.assertRaises(ValueError): monthly_anomalies(f.drop(f.index[0]))

    def test_annual_trend_and_missing(self):
        years=np.arange(1991,2021)
        f=native("nbcn","ths200y0","y",[f"{y}-01-01" for y in years],10+.03*(years-1991),
                 "°C","homogeneous annual mean")
        a=annual_trend(f,start_year=1991,end_year=2020)
        self.assertAlmostEqual(a["slope_per_decade"],.3)
        with self.assertRaises(ValueError): annual_trend(f.drop(f.index[0]),start_year=1991,end_year=2020)

    def test_precipitation_no_invented_bounds(self):
        f=native("nbcn-precip","rhs150m0","m",["2020-01-01"],[35],"mm","homogeneous monthly sum")
        self.assertEqual(f.value.iloc[0],35)
        self.assertTrue(pd.isna(f.start.iloc[0]))
        self.assertEqual(f.attrs["quantity"],"total_precipitation_mm")

    def test_snow_state(self):
        f=native("nime","hto000d0","d",["2020-01-01"],[5],"cm","total snow depth morning measurement at 6 UTC")
        self.assertEqual(f.start.iloc[0].hour,6)
        self.assertEqual(f.hours.iloc[0],0)
        self.assertEqual(f.attrs["quantity"],"manual_snow_depth_cm")

    def test_deviation_not_absolute_temperature(self):
        raw=pd.DataFrame([("th9120mv","m","°C","deviation of homogeneous monthly mean")],
            columns=["parameter","granularity","unit","description"])
        self.assertEqual(dictionary_audit("nbcn",raw)["th9120mv"]["status"],"metadata_mismatch")

if __name__=="__main__":
    unittest.main()
