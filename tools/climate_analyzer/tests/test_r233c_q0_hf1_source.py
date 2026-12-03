"""HF1 regression fixtures based on documented source variants, not live CSV."""
import unittest
from urllib.error import HTTPError
import json
import pandas as pd

from epw_climate_analyzer.meteoswiss import (
    DATA, STAC, COLLECTION, read_csv, parse_observations, discover_assets,
)
from epw_climate_analyzer.meteoswiss_registry import reconcile_dictionary, normalize_parameter
from epw_climate_analyzer.meteoswiss_scientific import calendar_aggregate
from epw_climate_analyzer.meteoswiss_physics import inventory_windows
from epw_climate_analyzer.meteoswiss_audit import parameter_audit

class HF1SourceTests(unittest.TestCase):
    def test_documented_legacy_timestamp_and_quoted_columns(self):
        raw=b"station_abbr;'REFERENCE_TS';'gre000m0'\nHAI;01.01.2020 00:00;100\n"
        f=parse_observations(raw,"HAI","m")
        self.assertEqual(list(f),["gre000m0"])
        self.assertEqual(f.iloc[0,0],100)
        self.assertEqual(f.attrs["source_csv_headers"],("station_abbr","'REFERENCE_TS'","'gre000m0'"))

    def test_reject_alias_collisions(self):
        for raw in (b"REFERENCE_TS;reference_timestamp\n1;2\n",
                    b"'gre000m0';gre000m0\n1;2\n",
                    b"'';gre000m0\n1;2\n"):
            with self.subTest(raw=raw),self.assertRaises(ValueError):
                read_csv(raw)

    def test_original_flag_token(self):
        f=read_csv(b"'REFERENCE_TS';'quality_flag';value\n01.01.2020 00:00;01;\n")
        self.assertEqual(f.quality_flag.iloc[0],"01")
        self.assertTrue(pd.isna(f.value.iloc[0]))

    def test_pagination_keeps_now_opt_in(self):
        name="ogd-smn_ber_t_now.csv"
        item={"id":"ber","collection":COLLECTION,"assets":{name:{"href":f"{DATA}/ber/{name}"}}}
        def fetch(url):
            if url==STAC+"/items/ber":
                raise HTTPError(url,404,"Not found",{},None)
            return json.dumps({"features":[item],"links":[]}).encode()
        self.assertEqual(len(discover_assets("BER",fetch)),0)
        self.assertEqual(discover_assets("BER",fetch,include_now=True)[0].name,name)

    def test_distinct_utc_and_climatological_precipitation(self):
        raw=pd.DataFrame({"rre150d0":[4],"rka150d0":[7]},
                         index=pd.to_datetime(["2024-01-01"],utc=True))
        raw.attrs.update(resolution="d",station_id="BER",provider="meteoswiss")
        metadata=pd.DataFrame([
            ("rre150d0","d","mm","daily sum"),
            ("rka150d0","d","mm","daily total 00:00 - 24:00 UTC")],
            columns=["parameter","granularity","unit","description"])
        audit=reconcile_dictionary(metadata)
        windows={c:[(pd.Timestamp("1900-01-01",tz="UTC"),None)] for c in raw}
        a=normalize_parameter(raw,"rre150d0",audit,windows)
        b=normalize_parameter(raw,"rka150d0",audit,windows)
        self.assertEqual(a.start.iloc[0].hour,6)
        self.assertEqual(b.start.iloc[0].hour,0)
        self.assertNotEqual(a.attrs["quantity"],b.attrs["quantity"])
        self.assertEqual(calendar_aggregate(b,"day").value.iloc[0],7)
        with self.assertRaises(ValueError):
            calendar_aggregate(b,"day",day_offset_hours=6)
        metadata.loc[1,"description"]="daily total"
        self.assertEqual(reconcile_dictionary(metadata)["rka150d0"]["status"],"metadata_mismatch")

    def test_actual_inventory_and_parameter_schema(self):
        parameters=pd.DataFrame([{
            "parameter_shortname":"tre200h0","parameter_description_en":"Air temperature; hourly mean",
            "parameter_granularity":"h","parameter_unit":"°C","parameter_datatype":"float",
            "parameter_decimals":"1"}])
        inventory=pd.DataFrame([{"station_abbr":"BER","parameter_shortname":"tre200h0",
            "meas_cat_nr":"1","data_since":"01.01.2018","data_till":"31.12.2024","owner":"MeteoSwiss"}])
        stations=pd.DataFrame({"station_id":["BER"]})
        windows=inventory_windows(inventory,"BER")
        self.assertEqual(windows["tre200h0"],[(pd.Timestamp("2018-01-01",tz="UTC"),pd.Timestamp("2024-12-31",tz="UTC"))])
        report=parameter_audit(parameters,inventory,stations)
        self.assertEqual(report["parameters"][0]["decimal_places"],"1")
        self.assertEqual(report["unknown_inventory_codes"],[])
        self.assertEqual(report["unknown_inventory_stations"],[])
        # Conflicting aliases remain invalid instead of silently choosing one.
        with self.assertRaises(ValueError):
            inventory_windows(inventory.assign(data_until="01.01.2020"),"BER")

    def test_network_metadata_receipts_before_station_rejection(self):
        from epw_climate_analyzer.meteoswiss_networks import NETWORKS, collection_metadata
        n=NETWORKS["smn-precip"]
        assets={}
        contents={}
        for role,body in {
            "stations":b"station_abbr;station_name;station_canton;station_height_masl;station_coordinates_wgs84_lat;station_coordinates_wgs84_lon\\nABCD;Fixture;BE;500;46;7\\n",
            "parameters":b"parameter_shortname;parameter_unit\\nrre150z0;mm\\n",
            "datainventory":b"station_abbr;parameter_shortname;data_since;data_till\\nABCD;rre150z0;01.01.2020;\\n",
        }.items():
            name=f"{n.slug}_meta_{role}.csv"
            url=f"https://data.geo.admin.ch/{n.collection}/{name}"
            assets[name]={"href":url}
            contents[url]=body.replace(b"\\n",b"\n")
        contents[n.endpoint]=json.dumps({"id":n.collection,"assets":assets}).encode()
        receipts={}
        with self.assertRaisesRegex(ValueError,"Invalid automatic precipitation station identifier"):
            collection_metadata(n,fetch=contents.__getitem__,evidence_callback=receipts.__setitem__)
        self.assertEqual(set(receipts),{"stations","parameters","datainventory"})
        self.assertEqual(receipts["stations"]["records"][0]["station_abbr"],"ABCD")
        self.assertEqual(len(receipts["stations"]["sha256"]),64)

if __name__=="__main__":
    unittest.main()
