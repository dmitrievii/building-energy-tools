"""Read-only, language-independent GeoNames settlement search (R2.24 A)."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import sqlite3
import unicodedata as ud

SCHEMA_VERSION = 2
DEFAULT_PATH = Path(__file__).parent / "data" / "geographic_index.sqlite3"


def normalize_name(value: str) -> str:
    """Unicode canonical/compatibility normalization and case folding."""
    return " ".join(ud.normalize("NFKC", value).casefold().split())


def fold_name(value: str) -> str:
    """Accent-insensitive Latin matching without removing other scripts' marks."""
    result = []
    latin = False
    for ch in ud.normalize("NFD", normalize_name(value)):
        if ud.category(ch).startswith("M"):
            if not latin:
                result.append(ch)
        else:
            latin = ud.name(ch, "").startswith("LATIN ")
            result.append(ch)
    return ud.normalize("NFC", "".join(result))


def prefix_end(value: str) -> str | None:
    for i in range(len(value) - 1, -1, -1):
        cp = ord(value[i])
        if cp < 0x10ffff:
            nxt = cp + 1
            if nxt == 0xd800:
                nxt = 0xe000
            return value[:i] + chr(nxt)
    return None


@dataclass(frozen=True)
class GeographicPlace:
    geonameid: int
    name: str
    ascii_name: str
    country_code: str
    country_name: str
    admin1_code: str
    admin1_name: str
    admin2_code: str
    admin2_name: str
    latitude: float
    longitude: float
    population: int
    feature_code: str
    matched_name: str
    matched_language: str
    match_kind: str


class GazetteerUnavailable(RuntimeError):
    """No compatible local snapshot; caller may retain legacy search."""


def connect_index(path: str | Path = DEFAULT_PATH) -> sqlite3.Connection:
    path = Path(path).resolve()
    if not path.is_file():
        raise GazetteerUnavailable(f"Missing geographic index: {path}")
    db = None
    try:
        db = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA query_only=ON")
        db.execute("PRAGMA cache_size=-4096")
        version = db.execute("PRAGMA user_version").fetchone()[0]
        ready = db.execute("SELECT value FROM metadata WHERE key='complete'").fetchone()
        if version != SCHEMA_VERSION or not ready or ready[0] != "1":
            raise GazetteerUnavailable("Incompatible or incomplete geographic index")
        return db
    except (sqlite3.Error, GazetteerUnavailable) as exc:
        if db is not None:
            db.close()
        raise GazetteerUnavailable(str(exc)) from exc


def search_places(query: str, *, path: str | Path = DEFAULT_PATH,
                  country_code: str | None = None, limit: int = 20) -> list[GeographicPlace]:
    """Exact before prefix, original spelling before accent fold, stable ID ties.

    All names participate regardless of UI language. Country filter is optional.
    Results are unique by geonameid, never by spelling or proximity.
    """
    if not isinstance(query, str) or len(query) > 256 or "\x00" in query:
        raise ValueError("Invalid geographic search query")
    if type(limit) is not int or not 1 <= limit <= 100:
        raise ValueError("limit must be an integer from 1 to 100")
    if country_code is not None:
        country_code = country_code.upper()
        if len(country_code) != 2 or not country_code.isascii() or not country_code.isalpha():
            raise ValueError("country_code must be ISO alpha-2")
    exact, folded = normalize_name(query), fold_name(query)
    if not exact:
        return []
    # Each UNION branch is an indexed equality or range scan (no wildcard SQL).
    clauses, args = [], []
    for field, term, rank in (("norm", exact, 0), ("folded", folded, 1)):
        clauses.append(f"SELECT id, {rank} AS rank FROM alias WHERE {field} = ?")
        args.append(term)
    if len(exact) >= 2:
        for field, term, rank in (("norm", exact, 2), ("folded", folded, 3)):
            end = prefix_end(term)
            if term and end is not None:
                clauses.append(f"SELECT id, {rank} AS rank FROM alias WHERE {field} >= ? AND {field} < ?")
                args.extend((term, end))
    sql = """
      WITH hits AS (""" + " UNION ALL ".join(clauses) + """),
      best AS (
        SELECT p.*, a.name AS matched_name, a.language AS matched_language,
               h.rank, a.priority,
               ROW_NUMBER() OVER (PARTITION BY p.geonameid
                 ORDER BY CASE WHEN a.name IN (p.name,p.ascii_name) THEN 0 ELSE 1 END, h.rank, a.priority, a.name, a.language, a.id) AS rn
        FROM hits h JOIN alias a ON a.id=h.id
        JOIN place p ON p.geonameid=a.geonameid
        WHERE (? IS NULL OR p.country_code=?)
      )
      SELECT geonameid,name,ascii_name,country_code,country_name,admin1_code,
             admin1_name,admin2_code,admin2_name,latitude,longitude,population,
             feature_code,matched_name,matched_language,rank
      FROM best WHERE rn=1
      ORDER BY CASE WHEN matched_name IN (name,ascii_name) THEN 0 ELSE 1 END, rank, CASE WHEN priority >= 4 THEN 1 ELSE 0 END,
               population DESC, priority, geonameid LIMIT ?
    """
    db = connect_index(path)
    try:
        rows = db.execute(sql, (*args, country_code, country_code, limit)).fetchall()
        kinds = ("exact", "folded_exact", "prefix", "folded_prefix")
        return [GeographicPlace(**{k: row[k] for k in row.keys() if k != "rank"},
                                match_kind=kinds[row["rank"]]) for row in rows]
    finally:
        db.close()
