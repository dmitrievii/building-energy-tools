"""C2C independent official MeteoSwiss network catalogue and transport.

Network-specific identities and provenance are mandatory. STAC discovers
published archives; neither URLs nor station availability are synthesized.
No network is registered in the production browser here.
"""
from __future__ import annotations
from dataclasses import dataclass
import hashlib
import json
import re
from urllib.parse import urlparse
from urllib.request import build_opener, Request
import pandas as pd
from .meteoswiss import ROOT, MAX_BYTES, ATTRIBUTION, _station_id, _NoRedirect, read_csv, parse_stations, parse_observations


@dataclass(frozen=True)
class Network:
    key: str
    slug: str
    label: str
    resolutions: tuple[str,...]
    series_kind: str
    calendar: str = "utc_reference"
    @property
    def collection(self):
        return "ch.meteoschweiz."+self.slug
    @property
    def endpoint(self):
        return ROOT+"/api/stac/v1/collections/"+self.collection
    @property
    def dataset_key(self):
        return "meteoswiss:"+self.key

NETWORKS={x.key:x for x in (
    Network("smn","ogd-smn","SwissMetNet",tuple("thdmy"),"original"),
    Network("nbcn","ogd-nbcn","Swiss NBCN",tuple("dmy"),"homogenized"),
    # Official collection JSON mentions daily; product documentation only
    # documents m/y. Do not admit d until actual files and semantics confirm it.
    Network("nbcn-precip","ogd-nbcn-precip","Swiss NBCN Precipitation",tuple("my"),"homogenized"),
    Network("smn-precip","ogd-smn-precip","Automatic Precipitation",tuple("thdmy"),"automatic"),
    Network("nime","ogd-nime","Manual Precipitation & Snow",tuple("dmy"),"manual"),
    Network("tot","ogd-tot","Totaliser Precipitation",("y",),"totaliser","hydrological_year"),
)}

def network_station_id(network,value):
    """The actual automatic precipitation metadata has 3- and 5-character IDs.
    Never truncate, strip a prefix, or broaden another network's identity.
    """
    if network.key=="smn-precip":
        value=str(value).strip().upper()
        if not re.fullmatch(r"(?:[A-Z0-9]{3}|[A-Z]{5})",value):
            raise ValueError(f"Invalid automatic precipitation station identifier: {value!r}")
        return value
    return _station_id(value)

def official(network,url):
    p=urlparse(url)
    api="/api/stac/v1/collections/"+network.collection
    data="/"+network.collection+"/"
    if (p.scheme!="https" or p.netloc!="data.geo.admin.ch" or p.fragment
        or not (p.path==api or p.path.startswith(api+"/") or p.path.startswith(data))
        or any(x in (".","..") for x in p.path.split("/")) or "%" in p.path):
        raise ValueError("Untrusted network URL")
    return url

def network_fetch(network,url,*,timeout=45,max_bytes=MAX_BYTES):
    from .source_acquisition import source_bytes,collect_chunks
    clean=official(network,url)
    def download():
        req=Request(clean,headers={"User-Agent":"BuildingEnergyTools/MeteoSwiss-Candidate"})
        with build_opener(_NoRedirect()).open(req,timeout=timeout) as response:
            length=response.headers.get("Content-Length")
            if length and int(length)>max_bytes:
                raise ValueError("Network byte budget exceeded")
            from .source_acquisition import current
            if current() is None:
                data=response.read(max_bytes+1)
                if len(data)>max_bytes:raise ValueError("Network byte budget exceeded")
                return data
            return collect_chunks(iter(lambda:response.read(65536),b""),max_bytes,error="Network byte budget exceeded")
    return source_bytes("meteoswiss",clean,None,max_bytes,download)

def _get(network,url,fetch):
    return fetch(official(network,url)) if fetch is not None else network_fetch(network,url)

def collection_metadata(network,fetch=None,*,evidence_callback=None):
    collection=json.loads(_get(network,network.endpoint,fetch))
    if collection.get("id")!=network.collection:
        raise ValueError("Network collection mismatch")
    frames={}; evidence={}
    for role in ("stations","parameters","datainventory"):
        name=f"{network.slug}_meta_{role}.csv"
        asset=collection.get("assets",{}).get(name)
        if not asset:
            raise ValueError("Missing official metadata asset: "+name)
        url=asset["href"]
        if urlparse(url).path!="/"+network.collection+"/"+name:
            raise ValueError("Wrong network metadata path")
        data=_get(network,url,fetch)
        digest=hashlib.sha256(data).hexdigest()
        checksum=asset.get("file:checksum")
        if checksum and checksum!="1220"+digest:
            raise ValueError("Metadata checksum mismatch")
        frames[role]=read_csv(data)
        evidence[role]={"url":url,"sha256":digest,"stac_checksum":checksum,
                        "columns":list(frames[role]),"source_headers":list(frames[role].attrs.get("source_csv_headers", ())),
                        "rows":len(frames[role]),
                        "records":json.loads(frames[role].to_json(orient="records"))}
        if evidence_callback is not None:
            evidence_callback(role,evidence[role])
        # Preserve evidence for every role before validating station IDs.
        if role=="stations":
            station_data=data
    frames["normalized_stations"]=parse_stations(station_data,station_id_parser=lambda value:network_station_id(network,value))
    return frames,evidence

@dataclass(frozen=True)
class NetworkAsset:
    network: str
    station_id: str
    resolution: str
    lifecycle: str
    name: str
    href: str

def item_assets(network,item,*,include_now=False):
    station=network_station_id(network,item["id"])
    if item.get("collection")!=network.collection:
        raise ValueError("STAC item collection mismatch")
    pattern=re.compile(re.escape(network.slug)+r"[_-]"+re.escape(station.lower())+
        r"_(t|h|d|m|y)(?:_(historical(?:_[0-9]{4}-[0-9]{4})?|recent|now))?\.csv")
    found=[]; rejected=[]
    for name,obj in item.get("assets",{}).items():
        if not name.lower().endswith(".csv"):
            continue
        match=pattern.fullmatch(name)
        if not match or match[1] not in network.resolutions:
            rejected.append(name); continue
        r=match[1]; life=(match[2] or "single").split("_")[0]
        if life=="now" and (r not in "th" or network.series_kind not in ("automatic","original")):
            rejected.append(name); continue
        if life=="now" and not include_now:
            continue
        href=official(network,obj["href"])
        path=urlparse(href).path.split("/")
        if path[-1]!=name or path[-2].lower()!=station.lower():
            raise ValueError("STAC asset station/name mismatch")
        found.append(NetworkAsset(network.key,station,r,life,name,href))
    return tuple(sorted(found,key=lambda x:x.name)),tuple(rejected)

def enumerate_network(network,fetch=None,*,include_now=False):
    url=network.endpoint+"/items"; seen=set(); ids=set()
    for _ in range(100):
        if url in seen:
            raise ValueError("STAC pagination cycle")
        seen.add(url)
        page=json.loads(_get(network,url,fetch))
        if not isinstance(page.get("features"),list):
            raise ValueError("Missing STAC features")
        for item in page["features"]:
            station=network_station_id(network,item["id"])
            if station in ids:
                raise ValueError("Duplicate STAC station")
            ids.add(station)
            assets,rejected=item_assets(network,item,include_now=include_now)
            yield station,assets,rejected
        links=[x["href"] for x in page.get("links",[]) if x.get("rel")=="next"]
        if not links:
            return
        if len(links)!=1:
            raise ValueError("Ambiguous next page")
        url=links[0]
    raise ValueError("STAC page budget exhausted")

def network_catalogue(network,stations,items):
    """Project metadata to shared browser contract with dataset-qualified ID.

    The legacy shared builder overwrites station_group_id, so pass network
    dataset key as injected provider registration key, never global registry.
    """
    lookup={s:(assets,rejected) for s,assets,rejected in items}
    rows=[]
    for _,row in stations.iterrows():
        station=str(row.station_id)
        assets,rejected=lookup.get(station,((),()))
        if not assets:
            continue
        v=row.to_dict()
        v.update(provider=network.dataset_key,source_provider="meteoswiss",
                 country="CHE",dataset=network.label,network=network.key,
                 station_group_id=network.dataset_key+":"+station,
                 native_resolutions=tuple(r for r in network.resolutions if any(a.resolution==r for a in assets)),
                 series_kind=network.series_kind,calendar=network.calendar)
        rows.append(v)
    return pd.DataFrame(rows)

def load_network_asset(network,asset,fetch=None):
    if asset.network!=network.key or asset.resolution not in network.resolutions:
        raise ValueError("Archive network or resolution mismatch")
    if network_station_id(network,asset.station_id)!=asset.station_id:
        raise ValueError("Noncanonical archive station identity")
    data=_get(network,asset.href,fetch)
    from .measured_memory import checkpoint
    checkpoint("MeteoSwiss CSV parse",16*1024**2+len(data)*7)
    if network.calendar=="hydrological_year":
        # Annual label convention must be verified before assigning Oct-Sep bounds.
        # Preserve native reference exactly; never coerce to calendar-year start.
        raw=read_csv(data)
        if not {"station_abbr","reference_timestamp"}.issubset(raw) or raw.empty:
            raise ValueError("Invalid hydrological observation schema")
        if not raw.station_abbr.eq(asset.station_id).fillna(False).all():
            raise ValueError("Wrong station in hydrological archive")
        idx=pd.DatetimeIndex(pd.to_datetime(raw.pop("reference_timestamp"),format="%d.%m.%Y %H:%M",utc=True,errors="raise"))
        if idx.hasnans or idx.has_duplicates or idx.year.duplicated().any():
            raise ValueError("Invalid annual hydrological labels")
        f=raw.drop(columns="station_abbr")
        f.index=idx.rename("reference_timestamp_utc")
        f=f.sort_index()
    else:
        f=parse_observations(data,asset.station_id,asset.resolution,station_id_parser=lambda value:network_station_id(network,value))
    f.attrs.update(provider="meteoswiss",network=network.key,series_kind=network.series_kind,
                   station_id=asset.station_id,resolution=asset.resolution,
                   calendar=network.calendar,source_reference=asset.href,archive_lifecycle=asset.lifecycle,
                   source_sha256=hashlib.sha256(data).hexdigest(),attribution=ATTRIBUTION,
                   interval_semantics="hydrological_year_label_unqualified" if network.calendar=="hydrological_year" else f.attrs.get("interval_semantics","unknown"))
    return f

def load_network_period(network,assets,station,resolution,start,end,*,fetch=None,max_assets=24,include_now=False):
    station=network_station_id(network,station)
    lo,hi=pd.Timestamp(start),pd.Timestamp(end)
    if lo.tz is None or hi.tz is None or hi<lo or resolution not in network.resolutions:
        raise ValueError("Invalid UTC reference bounds/resolution")
    chosen=[]
    for a in assets:
        if (a.network,a.station_id,a.resolution)!=(network.key,station,resolution) or (a.lifecycle=="now" and not include_now):
            continue
        years=re.search(r"historical_(\d{4})-(\d{4})",a.name)
        if years and (int(years[1])>hi.year or int(years[2])<lo.year):
            continue
        chosen.append(a)
    if not chosen or len(chosen)>max_assets:
        raise ValueError("No matching archive or asset budget exceeded")
    from .measured_memory import checkpoint
    from .measured_progress import archive_counter
    advance=archive_counter(len(chosen))
    from .source_acquisition import FrameAssembly,current
    assembly=FrameAssembly()
    frames=[]; manifest=[];common_attrs=None;common_columns=None
    for a in chosen:
        checkpoint("MeteoSwiss next archive",32*1024**2)
        f=load_network_asset(network,a,fetch)
        s=f.loc[(f.index>=lo)&(f.index<=hi)].copy()
        if not s.empty:
            manifest.append({"url":a.href,"lifecycle":a.lifecycle,"sha256":f.attrs["source_sha256"],"records":len(s)})
            if current() is None:
                frames.append(s)
            else:
                # Check the full original archive schema and identity before
                # consolidating, including unselected fields and conflicts.
                keys=("network","station_id","resolution","series_kind","calendar")
                if common_attrs is None:
                    common_attrs=s.attrs.copy();common_columns=list(s.columns)
                if any(s.attrs.get(k)!=common_attrs.get(k) for k in keys) or set(s.columns)!=set(common_columns):
                    raise ValueError("Mixed network, station, cadence or archive schema")
                s=s[common_columns];s.attrs={}
                assembly.add(s)
        del f,s
        advance()
    if current() is not None:
        frames=assembly.frames()
        for f in frames:f.attrs=dict(common_attrs)
    if not frames:
        raise ValueError("No observations within requested reference interval")
    checkpoint("MeteoSwiss archive assembly",32*1024**2+sum(len(f)*(64+32*len(f.columns)) for f in frames))
    out=merge_network_frames(frames)
    out.attrs.pop("archive_lifecycle",None)
    out.attrs.pop("source_sha256",None)
    out.attrs.update(network=network.key,series_kind=network.series_kind,calendar=network.calendar,
                     archive_manifest=manifest,requested_start_utc=str(lo),requested_end_utc=str(hi))
    return out

def merge_network_frames(frames):
    if not frames:
        raise ValueError("No matching archives")
    attrs=frames[0].attrs.copy()
    keys=("network","station_id","resolution","series_kind","calendar")
    columns=list(frames[0].columns)
    for f in frames:
        if any(f.attrs.get(k)!=attrs.get(k) for k in keys) or set(f.columns)!=set(columns):
            raise ValueError("Mixed network, station, cadence or archive schema")
    joined=pd.concat([f[columns] for f in frames]).sort_index(kind="stable")
    for _,g in joined.loc[joined.index.duplicated(keep=False)].groupby(level=0):
        first=g.iloc[0]
        equal=g.eq(first).fillna(False) | (g.isna() & first.isna())
        if not equal.all().all():
            raise ValueError("Conflicting overlapping revisions")
    out=joined.loc[~joined.index.duplicated()].copy()
    out.attrs=attrs
    return out
