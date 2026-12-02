"""Deterministic offline fixture; no real data or external services required."""
import importlib.util
from pathlib import Path
import sqlite3
import tempfile
import unittest
from zipfile import ZipFile

from epw_climate_analyzer.geographic_search import (
    GazetteerUnavailable, fold_name, normalize_name, search_places,
)

spec = importlib.util.spec_from_file_location("build_geographic_index",
    Path(__file__).resolve().parents[1] / "scripts" / "build_geographic_index.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def row(gid,name,ascii_name,cc,pop,lat,lon):
    return [gid,name,ascii_name,"",lat,lon,"P","PPL",cc,"","01","02","","",pop,"","","","2026-01-01"]


def zip_rows(path,member,rows):
    with ZipFile(path,"w") as archive:
        archive.writestr(member,"\n".join("\t".join(map(str,r)) for r in rows)+"\n")


class GeographicSearchTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.db = self.root / "index.sqlite3"
        self.places = [
            row(1,"Moscow","Moscow","RU",12000000,55.75,37.62),
            row(2,"Moscow","Moscow","US",25000,46.73,-117),
            row(3,"München","Munchen","DE",1500000,48.14,11.58),
            row(4,"Beijing","Beijing","CN",21000000,39.9,116.4),
            row(5,"Graz","Graz","AT",300000,47.07,15.44),
        ]
        zip_rows(self.root/"cities500.zip","cities500.txt",self.places)
        aliases = [(1,"ru","Москва"),(1,"de","Moskau"),(1,"es","Moscú"),
                   (3,"ru","Мюнхен"),(3,"en","Munich"),(3,"es","Múnich"),
                   (4,"zh","北京"),(4,"es","Pekín"),(4,"ru","Пекин"),
                   (5,"ru","Грац"),(5,"ja","グラーツ"),(5,"ar","غراتس"),
                   (999,"en","Orphan"),(1,"link","https://example.com"),
                   (1,"post","123456"),(5,"en","O'Brien")]
        zip_rows(self.root/"alternateNamesV2.zip","alternateNamesV2.txt",
                 [[i,gid,lang,name,"1","","","","",""]
                  for i,(gid,lang,name) in enumerate(aliases,1)])
        (self.root/"countryInfo.txt").write_text("RU\tRUS\t643\tRS\tRussia\nUS\tUSA\t840\tUS\tUnited States\n",encoding="utf-8")
        (self.root/"admin1CodesASCII.txt").write_text("RU.01\tMoscow\tMoscow\t10\n",encoding="utf-8")
        (self.root/"admin2Codes.txt").write_text("RU.01.02\tDistrict\tDistrict\t20\n",encoding="utf-8")
        self.meta = builder.build_index(self.root,self.db)

    def search(self,q,**kwargs):
        return search_places(q,path=self.db,**kwargs)

    def test_multilingual_identity(self):
        for gid, queries in [(1,["Москва","Moscow","Moskau","Moscú","МОСКВА","moscu"]),
                             (3,["München","Munchen","Munich","Мюнхен","Múnich","Mu\u0308nchen"]),
                             (4,["北京","Beijing","Pekín","Пекин"]),
                             (5,["Graz","Грац","グラーツ","غراتس"])]:
            for q in queries:
                with self.subTest(q=q):
                    self.assertEqual(self.search(q)[0].geonameid,gid)

    def test_homonyms_and_country_filter(self):
        self.assertEqual([x.geonameid for x in self.search("Moscow")],[1,2])
        self.assertEqual(self.search("Moscow",country_code="us")[0].geonameid,2)
        hit=self.search("Москва")[0]
        self.assertEqual((hit.country_name,hit.admin1_name,hit.admin2_name),("Russia","Moscow","District"))
        self.assertEqual((hit.latitude,hit.longitude),(55.75,37.62))

    def test_prefix_and_literal_sql(self):
        self.assertEqual(self.search("Мос")[0].match_kind,"prefix")
        self.assertEqual(self.search("O'Brien")[0].geonameid,5)
        for q in ["%","_","' OR 1=1 --","123456","Orphan","https://example.com",""]:
            self.assertEqual(self.search(q),[])

    def test_unicode_policy(self):
        self.assertEqual(normalize_name("  ＭＯＳＣＯＷ  "),"moscow")
        self.assertEqual(fold_name("MÜNCHEN"),"munchen")
        self.assertNotEqual(fold_name("й"),fold_name("и"))
        self.assertEqual(fold_name("北京"),"北京")

    def test_provenance_and_indexes(self):
        self.assertEqual(self.meta["places"],5)
        self.assertEqual(len(self.meta["source_sha256"]),5)
        with sqlite3.connect(self.db) as db:
            plan=db.execute("EXPLAIN QUERY PLAN SELECT id FROM alias WHERE norm >= ? AND norm < ?",("mos","mot")).fetchall()
            self.assertIn("alias_norm",str(plan))
            self.assertEqual(db.execute("PRAGMA integrity_check").fetchone()[0],"ok")

    def test_unavailable_and_invalid(self):
        with self.assertRaises(GazetteerUnavailable):
            search_places("Graz",path=self.root/"missing.db")
        for kwargs in [{"limit":0},{"limit":101},{"country_code":"Austria"}]:
            with self.assertRaises(ValueError):
                self.search("Graz",**kwargs)

    def test_atomic_failure(self):
        old=builder.sha256(self.db)
        zip_rows(self.root/"cities500.zip","cities500.txt",[["invalid"]])
        with self.assertRaises(ValueError):
            builder.build_index(self.root,self.db)
        self.assertEqual(builder.sha256(self.db),old)


if __name__ == "__main__":
    unittest.main()
