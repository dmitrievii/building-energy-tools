"""R2.33C1 offline scientific/transport contracts; synthetic inputs only."""
import json
import unittest

import pandas as pd

from epw_climate_analyzer.meteoswiss import (
    COLLECTION, DATA, META, STAC, assets_from_item, discover_assets,
    hourly_semantics, load_metadata, parse_observations, parse_stations,
)
from epw_climate_analyzer.measured_catalogue import (
    MeasuredProvider, build_measured_catalogue, resolve_measured_station,
)


def csv(text):
    return text.encode("cp1252")


STATIONS = csv("station_abbr;station_name;station_canton;station_height_masl;station_coordinates_wgs84_lat;station_coordinates_wgs84_lon\nBER;Bern/Zollikofen;BE;553;46.99;7.46\n")
HEADER = "station_abbr;reference_timestamp;tre200h0;ure200h0\n"


class SwissMetNetTests(unittest.TestCase):
    def test_metadata_and_shared_catalogue_contract(self):
        stations, parameters, inventory = load_metadata({
            META["stations"]: STATIONS,
            META["parameters"]: csv("parameter;unit\ntre200h0;°C\n"),
            META["datainventory"]: csv("station;parameter\nBER;tre200h0\n"),
        }.__getitem__)
        self.assertEqual(stations.iloc[0].station_group_id, "meteoswiss:BER")
        self.assertEqual(parameters.iloc[0].unit, "°C")
        self.assertEqual(len(inventory), 1)
        providers = {"meteoswiss": MeasuredProvider("meteoswiss", "MeteoSwiss", "CHE", "meteoswiss")}
        catalog = build_measured_catalogue({"meteoswiss": stations}, providers=providers)
        self.assertEqual(resolve_measured_station(catalog, "meteoswiss:BER", providers=providers),
                         ("meteoswiss", "BER"))
        with self.assertRaises(ValueError):
            build_measured_catalogue({"meteoswiss": stations})

    def test_station_schema_and_duplicates(self):
        with self.assertRaises(ValueError):
            parse_stations(csv("station_abbr;station_name\nBER;Bern\n"))
        with self.assertRaises(ValueError):
            parse_stations(STATIONS + STATIONS.splitlines(keepends=True)[1])

    def test_assets_and_resolution(self):
        names = ["ogd-smn_ber_h_historical_2020-2029.csv", "ogd-smn_ber_m.csv",
                 "ogd-smn_ber_h_recent.csv", "ogd-smn_ber_t_recent.csv",
                 "ogd-smn_ber_h_now.csv"]
        item = {"id": "ber", "collection": COLLECTION,
                "assets": {n: {"href": f"{DATA}/ber/{n}"} for n in names}}
        assets = discover_assets("BER", lambda url: json.dumps(item).encode())
        self.assertEqual({a.name for a in assets}, set(names[:4]))
        with self.assertRaises(ValueError):
            assets_from_item(item, "LUG")
        item["assets"][names[0]]["href"] = "https://example.org/" + names[0]
        with self.assertRaises(ValueError):
            assets_from_item(item, "BER")

    def test_utc_missing_and_pre2018(self):
        f = parse_observations(csv(HEADER + "BER;31.12.2017 23:00;0;90\nBER;01.01.2018 00:00;2;\n"), "BER", "h")
        self.assertEqual(str(f.index.tz), "UTC")
        self.assertEqual(float(f.iloc[0].tre200h0), 0)
        self.assertTrue(pd.isna(f.iloc[1].ure200h0))
        self.assertEqual(hourly_semantics(f.index).tolist(), ["synop_reference", "interval_end"])

    def test_leap_months_are_not_fixed_duration(self):
        f = parse_observations(csv("station_abbr;reference_timestamp;tre200m0\nBER;01.02.2024 00:00;2\nBER;01.03.2024 00:00;5\n"), "BER", "m")
        self.assertEqual((f.index[1] - f.index[0]).days, 29)
        self.assertEqual(f.attrs["interval_semantics"], "interval_start")
        self.assertEqual(len(f), 2)

    def test_reject_wrong_station_duplicate_invalid_time(self):
        for rows in ("LUG;01.01.2024 00:00;1;2\n",
                     "BER;01.01.2024 00:10;1;2\n",
                     "BER;01.01.2024 00:00;1;2\nBER;01.01.2024 00:00;1;2\n"):
            with self.subTest(rows=rows), self.assertRaises(ValueError):
                parse_observations(csv(HEADER + rows), "BER", "h")


if __name__ == "__main__":
    unittest.main()
