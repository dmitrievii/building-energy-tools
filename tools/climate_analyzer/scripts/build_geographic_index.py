"""Offline GeoNames snapshot builder; never called by the public app."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import io
import json
import math
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from urllib.request import urlopen
from zipfile import ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from epw_climate_analyzer.geographic_search import SCHEMA_VERSION, normalize_name, fold_name

BASE = "https://download.geonames.org/export/dump/"
FILES = ("cities500.zip", "alternateNamesV2.zip", "countryInfo.txt",
         "admin1CodesASCII.txt", "admin2Codes.txt")
NON_NAMES = {"link", "post", "iata", "icao", "faac", "wkdt"}
SCHEMA = """
CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE place(
 geonameid INTEGER PRIMARY KEY, name TEXT NOT NULL, ascii_name TEXT NOT NULL,
 country_code TEXT NOT NULL, country_name TEXT NOT NULL,
 admin1_code TEXT NOT NULL, admin1_name TEXT NOT NULL,
 admin2_code TEXT NOT NULL, admin2_name TEXT NOT NULL,
 latitude REAL NOT NULL, longitude REAL NOT NULL, population INTEGER NOT NULL,
 feature_code TEXT NOT NULL);
CREATE TABLE alias(
 id INTEGER PRIMARY KEY, geonameid INTEGER NOT NULL REFERENCES place(geonameid),
 name TEXT NOT NULL, language TEXT NOT NULL, norm TEXT NOT NULL,
 folded TEXT NOT NULL, priority INTEGER NOT NULL,
 UNIQUE(geonameid,name,language));
CREATE TABLE region_ref(kind TEXT NOT NULL, code TEXT NOT NULL, geonameid INTEGER NOT NULL,
 PRIMARY KEY(kind,code));
CREATE TABLE region_alias(geonameid INTEGER NOT NULL, language TEXT NOT NULL,
 name TEXT NOT NULL, priority INTEGER NOT NULL, PRIMARY KEY(geonameid,language,name));
"""


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rows(path, member=None):
    if member:
        with ZipFile(path) as archive, archive.open(member) as raw:
            with io.TextIOWrapper(raw, encoding="utf-8") as handle:
                for line in handle:
                    if line.strip() and not line.startswith("#"):
                        yield line.rstrip("\r\n").split("\t")
    else:
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip() and not line.startswith("#"):
                    yield line.rstrip("\r\n").split("\t")


def alias_row(gid, name, lang, priority):
    norm = normalize_name(name)
    if not norm or "\x00" in name:
        return None
    return (gid, name, lang, norm, fold_name(name), priority)


def build_index(source_dir, output, *, places_file="cities500.zip"):
    source_dir, output = Path(source_dir), Path(output)
    names = (places_file, *FILES[1:])
    if places_file not in ("cities500.zip", "allCountries.zip"):
        raise ValueError("Unsupported GeoNames settlement dump")
    hashes = {name: sha256(source_dir / name) for name in names}
    country_rows = list(rows(source_dir / "countryInfo.txt"))
    admin1_rows = list(rows(source_dir / "admin1CodesASCII.txt"))
    admin2_rows = list(rows(source_dir / "admin2Codes.txt"))
    countries = {r[0]: r[4] for r in country_rows}
    admin1 = {r[0]: r[1] for r in admin1_rows}
    admin2 = {r[0]: r[1] for r in admin2_rows}
    regions = [(kind, r[0], int(r[col])) for kind, records, col in
               (("country",country_rows,16),("admin1",admin1_rows,3),("admin2",admin2_rows,3))
               for r in records if len(r)>col and r[col].isdigit() and int(r[col])>0]
    region_ids = {row[2] for row in regions}
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=output.name + ".", suffix=".tmp", dir=output.parent)
    os.close(fd)
    tmp = Path(tmp_name)
    db = None
    try:
        db = sqlite3.connect(tmp)
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("PRAGMA cache_size=-16384")
        db.execute("PRAGMA temp_store=FILE")
        db.executescript(SCHEMA)
        db.executemany("INSERT INTO region_ref VALUES(?,?,?)", regions)
        db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        ids = set()
        batch = []
        insert = """INSERT INTO alias(geonameid,name,language,norm,folded,priority)
                    VALUES(?,?,?,?,?,?) ON CONFLICT(geonameid,name,language)
                    DO UPDATE SET priority=min(priority,excluded.priority)"""
        for r in rows(source_dir / places_file, places_file.replace(".zip", ".txt")):
            if len(r) != 19:
                raise ValueError("Invalid GeoNames place record")
            if r[6] != "P":
                continue
            gid, lat, lon, pop = int(r[0]), float(r[4]), float(r[5]), int(r[14] or 0)
            if not (math.isfinite(lat) and math.isfinite(lon) and -90 <= lat <= 90
                    and -180 <= lon <= 180 and gid > 0 and pop >= 0 and r[1]):
                raise ValueError(f"Invalid settlement {gid}")
            cc, a1, a2 = r[8], r[10], r[11]
            db.execute("INSERT INTO place VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                       (gid,r[1],r[2],cc,countries.get(cc,cc),a1,
                        admin1.get(f"{cc}.{a1}",""),a2,
                        admin2.get(f"{cc}.{a1}.{a2}",""),lat,lon,pop,r[7]))
            ids.add(gid)
            for name, priority in ((r[1],0),(r[2],2)):
                item = alias_row(gid,name,"",priority)
                if item:
                    batch.append(item)
            # V2 is the language/flag authority; the short dump alias field
            # is intentionally not imported because it can bypass those flags.
            if len(batch) >= 10000:
                db.executemany(insert,batch)
                batch.clear()
        if not ids:
            raise ValueError("No settlements in source dump")
        db.executemany(insert,batch)
        batch.clear()
        region_batch = []
        region_insert = """INSERT INTO region_alias VALUES(?,?,?,?)
            ON CONFLICT(geonameid,language,name) DO UPDATE SET priority=min(priority,excluded.priority)"""
        for r in rows(source_dir / "alternateNamesV2.zip", "alternateNamesV2.txt"):
            if len(r) != 10:
                raise ValueError("Invalid alternateNamesV2 record")
            gid = int(r[1])
            if r[2].lower() in NON_NAMES:
                continue
            priority = 5 if r[7] == "1" else 4 if r[6] == "1" else 1 if r[4] == "1" else 3
            if gid in region_ids and r[2] in ("en","de","es","ru") and priority < 4 and normalize_name(r[3]):
                region_batch.append((gid,r[2],r[3],priority))
                if len(region_batch) >= 10000:
                    db.executemany(region_insert,region_batch)
                    region_batch.clear()
            if gid not in ids:
                continue
            item = alias_row(gid,r[3],r[2],priority)
            if item:
                batch.append(item)
            if len(batch) >= 10000:
                db.executemany(insert,batch)
                batch.clear()
        db.executemany(insert,batch)
        db.executemany(region_insert,region_batch)
        db.executescript("""
        CREATE INDEX alias_norm ON alias(norm);
        CREATE INDEX alias_folded ON alias(folded);
        CREATE INDEX alias_place ON alias(geonameid);
        CREATE INDEX alias_display ON alias(geonameid,language,priority,name);
        CREATE INDEX region_display ON region_alias(geonameid,language,priority,name);
        ANALYZE;
        """)
        count = db.execute("SELECT count(*) FROM alias").fetchone()[0]
        metadata = {
            "schema_version": SCHEMA_VERSION, "provider": "GeoNames",
            "source_url": BASE, "license": "CC BY 4.0",
            "license_url": "https://creativecommons.org/licenses/by/4.0/",
            "coverage": places_file, "source_sha256": hashes,
            "built_at_utc": datetime.now(timezone.utc).isoformat(),
            "places": len(ids), "aliases": count, "complete": "1",
            "region_refs": len(regions),
            "region_aliases": db.execute("SELECT count(*) FROM region_alias").fetchone()[0],
            "unicode_version": __import__("unicodedata").unidata_version,
        }
        db.executemany("INSERT INTO metadata VALUES(?,?)",
                       [(k, v if isinstance(v,str) else json.dumps(v,sort_keys=True))
                        for k,v in metadata.items()])
        db.commit()
        if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise ValueError("SQLite integrity check failed")
        if db.execute("PRAGMA foreign_key_check").fetchone() is not None:
            raise ValueError("SQLite foreign key check failed")
        db.close()
        db = None
        os.replace(tmp,output)
        return metadata
    finally:
        if db is not None:
            db.close()
        tmp.unlink(missing_ok=True)


def download_sources(directory, names):
    directory.mkdir(parents=True, exist_ok=True)
    for name in names:
        target = directory / name
        fd, tmp = tempfile.mkstemp(dir=directory, suffix=".download")
        try:
            with os.fdopen(fd,"wb") as out, urlopen(BASE + name, timeout=120) as src:
                for chunk in iter(lambda: src.read(1024*1024),b""):
                    out.write(chunk)
            os.replace(tmp,target)
        finally:
            Path(tmp).unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--places-file", choices=["cities500.zip","allCountries.zip"], default="cities500.zip")
    parser.add_argument("--download", action="store_true")
    args = parser.parse_args()
    if args.download:
        download_sources(args.source_dir,(args.places_file,*FILES[1:]))
    meta = build_index(args.source_dir,args.output,places_file=args.places_file)
    print(json.dumps({**meta,"database_bytes":args.output.stat().st_size,
                      "database_sha256":sha256(args.output)},indent=2,ensure_ascii=False))


if __name__ == "__main__":
    main()
