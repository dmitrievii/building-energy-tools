"""Localized display projection; never changes geographic search identity."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import os

from .geographic_search import DEFAULT_PATH, GeographicPlace, connect_index, normalize_name
from .i18n.locale import require_locale
from .i18n.formatting import format_number


def configured_index() -> Path:
    override=os.environ.get("IGE_GEOGRAPHIC_INDEX")
    if override:
        return Path(override)
    if DEFAULT_PATH.is_file():
        return DEFAULT_PATH
    from .geographic_distribution import installed_index
    bundle=Path(os.environ.get("IGE_GEOGRAPHIC_BUNDLE",str(DEFAULT_PATH.parent / "geographic_bundle")))
    return installed_index(bundle)


@dataclass(frozen=True)
class LocalizedPlace:
    place: GeographicPlace
    title: str
    detail: str
    coordinates: str


def localize_places(places: list[GeographicPlace], *, locale: str,
                    path: str | Path = DEFAULT_PATH) -> list[LocalizedPlace]:
    require_locale(locale)
    if not places:
        return []
    db = connect_index(path)
    try:
        def region(kind, code, fallback):
            hit = db.execute("""SELECT a.name FROM region_ref r JOIN region_alias a
                ON a.geonameid=r.geonameid WHERE r.kind=? AND r.code=? AND a.language=?
                ORDER BY a.priority,a.name LIMIT 1""",(kind,code,locale)).fetchone()
            return hit[0] if hit else fallback
        output = []
        for p in places:
            name = db.execute("""SELECT name FROM alias WHERE geonameid=? AND language=?
                AND priority<4 ORDER BY priority,name LIMIT 1""",(p.geonameid,locale)).fetchone()
            title = name[0] if name else p.name
            if normalize_name(title) != normalize_name(p.name):
                title += f" ({p.name})"
            country = region("country",p.country_code,p.country_name)
            a1 = region("admin1",f"{p.country_code}.{p.admin1_code}",p.admin1_name)
            a2 = region("admin2",f"{p.country_code}.{p.admin1_code}.{p.admin2_code}",p.admin2_name)
            detail = " · ".join(dict.fromkeys(x for x in (country,a1,a2,p.country_code) if x))
            lat = format_number(p.latitude,locale=locale,decimals=4)
            lon = format_number(p.longitude,locale=locale,decimals=4)
            output.append(LocalizedPlace(p,title,detail,f"{lat}° / {lon}°"))
        return output
    finally:
        db.close()
