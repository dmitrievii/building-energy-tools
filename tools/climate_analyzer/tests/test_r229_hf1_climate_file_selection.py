"""R2.29 HF1 — canonical climate-file selection and download authority."""
import unittest
from io import BytesIO
from unittest.mock import patch
from zipfile import ZipFile, ZIP_DEFLATED

import pandas as pd

from epw_climate_analyzer.climate_file_selection import file_options, select_climate_file
from epw_climate_analyzer.climate_sources import (
    download_station_epw, _extract_epw_from_zip, DownloadResult,
)
from epw_climate_analyzer.i18n.locale import set_locale
from test_security_boundaries import valid_epw_bytes


def catalog():
    return pd.DataFrame([
        dict(station_id="AUT_Wien_TMYx.2009-2023", name="Wien", country="AUT",
             dataset="TMYx", download_url="https://climate.onebuilding.org/AUT_Wien_TMYx.2009-2023.zip"),
        dict(station_id="AUT_Wien_TMYx.2011-2025", name="Wien", country="AUT",
             dataset="TMYx", download_url="https://climate.onebuilding.org/AUT_Wien_TMYx.2011-2025.zip"),
        dict(station_id="AUT_Graz_TMYx.2011-2025", name="Graz", country="AUT",
             dataset="TMYx", download_url="https://climate.onebuilding.org/AUT_Graz_TMYx.2011-2025.zip"),
    ], index=[9, 3, 5])


class FakeArea:
    def __init__(self):
        self.state = {}
        self.last = None

    def selectbox(self, label, options, **kwargs):
        self.last = (label, options, kwargs)
        # Native return is deliberately non-authoritative.
        return options[-1]

    def click(self, identity):
        _, _, kwargs = self.last
        self.state[kwargs["key"]] = identity
        return kwargs["on_change"](*kwargs["args"])


class R229HF1(unittest.TestCase):
    def test_labels_unique_and_rows_not_index_owned(self):
        df = catalog()
        opts = file_options(df)
        self.assertEqual(len(opts), 3)
        self.assertEqual(len(set(v[2] for v in opts.values())), 3)
        self.assertEqual(list(opts), df.station_id.tolist())
        self.assertIn("2011-2025", opts[df.iloc[1].station_id][2])
        self.assertEqual(opts[df.iloc[1].station_id][0], 1)
        self.assertIn("Wien", file_options(df, include_station=True)[df.iloc[1].station_id][2])

    def test_canonical_selection_across_locales_and_reorder(self):
        df = catalog().iloc[:2]
        for key in ("station_climate_choice_file", "_r229_comparison_file"):
            area = FakeArea()
            def render(rows):
                return select_climate_file(area, area.state, "File", rows, key=key)
            self.assertEqual(render(df).station_id, df.iloc[0].station_id)
            desired = df.iloc[1].station_id
            self.assertTrue(area.click(desired))
            self.assertEqual(render(df).station_id, desired)
            old = area.last[2]
            for loc in ("ru", "de", "es", "en"):
                set_locale(area.state, loc)
                self.assertEqual(render(df.iloc[::-1]).station_id, desired)
                self.assertEqual(area.last[2]["index"], 0)
                self.assertIn("__i18n_"+loc, area.last[2]["key"])
            area.state[old["key"]] = df.iloc[0].station_id
            self.assertFalse(old["on_change"](*old["args"]))
            self.assertEqual(render(df).station_id, desired)
            self.assertEqual(render(df.iloc[:1]).station_id, df.iloc[0].station_id)
            self.assertIsNone(render(df.iloc[:0]))
            self.assertNotIn(key, area.state)
            self.assertFalse(old["on_change"](*old["args"]))

    def test_locale_generation_and_filter_change_reject_invalid_event(self):
        df = catalog()
        area = FakeArea()
        key = "choice"
        select_climate_file(area, area.state, "File", df.iloc[:2], key=key)
        old = area.last[2]
        set_locale(area.state, "ru")
        selected = select_climate_file(area, area.state, "Файл", df.iloc[2:], key=key)
        self.assertEqual(selected.station_id, df.iloc[2].station_id)
        area.state[old["key"]] = df.iloc[1].station_id
        self.assertFalse(old["on_change"](*old["args"]))
        self.assertEqual(area.state[key], df.iloc[2].station_id)
        self.assertFalse(area.click(df.iloc[0].station_id))

    def test_duplicate_identity_rejected_unless_exact_url(self):
        df = catalog()
        duplicated = pd.concat([df, df.iloc[:1]])
        self.assertEqual(len(file_options(duplicated)), 3)
        conflicting = df.iloc[:1].copy()
        conflicting["download_url"] = df.iloc[1].download_url
        with self.assertRaisesRegex(ValueError, "Ambiguous climate file ID"):
            file_options(pd.concat([df, conflicting]))

    def test_selected_row_is_exact_download_request(self):
        df = catalog().iloc[:2]
        area = FakeArea()
        select_climate_file(area, area.state, "File", df, key="file")
        area.click(df.iloc[1].station_id)
        selected = select_climate_file(area, area.state, "File", df.iloc[::-1], key="file")
        name = selected.station_id + ".epw"
        result = DownloadResult(name, valid_epw_bytes(), selected.station_id+".zip", "application/zip", selected.download_url)
        with patch("epw_climate_analyzer.climate_sources.download_climate_file", return_value=result) as fetch:
            self.assertIs(download_station_epw(selected), result)
            fetch.assert_called_once_with(df.iloc[1].download_url)
        wrong = DownloadResult(df.iloc[0].station_id+".epw", result.payload, result.extracted_from, result.content_type, result.source_url)
        with patch("epw_climate_analyzer.climate_sources.download_climate_file", return_value=wrong):
            with self.assertRaisesRegex(ValueError, "period differs"):
                download_station_epw(selected)

    def test_archive_multiple_members_exact_match_or_refusal(self):
        def archive(*names):
            buf = BytesIO()
            with ZipFile(buf, "w", ZIP_DEFLATED) as z:
                for name in names:
                    z.writestr(name, valid_epw_bytes())
            return buf.getvalue()
        desired = "AUT_Wien_TMYx.2011-2025"
        payload = archive("other.epw", "folder/"+desired+".epw")
        name, data = _extract_epw_from_zip(payload, desired+".zip")
        self.assertEqual(name, desired+".epw")
        self.assertEqual(data, valid_epw_bytes())
        with self.assertRaisesRegex(ValueError, "ambiguous EPW"):
            _extract_epw_from_zip(archive("a.epw", "b.epw"), desired+".zip")
        with self.assertRaisesRegex(ValueError, "ambiguous EPW"):
            _extract_epw_from_zip(archive("a/"+desired+".epw", "b/"+desired+".epw"), desired+".zip")

    def test_actual_download_pipeline_uses_selected_archive(self):
        df = catalog()
        selected = df.iloc[1]
        buf = BytesIO()
        with ZipFile(buf, "w", ZIP_DEFLATED) as z:
            z.writestr(selected.station_id+".epw", valid_epw_bytes())
        with patch("epw_climate_analyzer.climate_sources._download_limited",
                   return_value=(buf.getvalue(),"application/zip",selected.download_url)) as fetch:
            result = download_station_epw(selected)
            self.assertEqual(result.file_name, selected.station_id+".epw")
            self.assertEqual(result.payload, valid_epw_bytes())
            self.assertEqual(result.source_url, selected.download_url)
            fetch.assert_called_once_with(selected.download_url, timeout_s=120)


if __name__ == "__main__":
    unittest.main()
