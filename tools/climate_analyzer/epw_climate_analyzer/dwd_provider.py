"""Universal DWD adapter: original fixed-cadence engine plus native KL calendars.

A catalogue entry is not production admission. No annual or monthly value is
expanded to hours. The old fixed-cadence numerical frame is returned unchanged.
"""
from datetime import datetime, time, timezone, timedelta
from urllib.parse import urlsplit
import re

import numpy as np
import pandas as pd
import requests

from . import dwd as legacy
from . import dwd_calendar as kl
from . import dwd_daily as daily
from . import dwd_calendar_products as calendar_products
from .climate_model import (CANONICAL_VARIABLES, CanonicalClimateDataset,
                            ClimateLocation, ClimateTemporalMetadata, ClimateProvenance)
from .dataset_binding import BoundClimateDataset, FieldBinding
from .provider_contract import CollectionKey, StationKey, Station, Variable, Coverage, Evidence, Statistic
from .temporal_contract import Resolution, ReferenceRole

COLLECTIONS = (
    CollectionKey("dwd","cdc-10min",Resolution.TEN_MINUTE),
    CollectionKey("dwd","cdc-hourly",Resolution.HOURLY),
    CollectionKey("dwd","cdc-daily-kl",Resolution.DAILY),
    CollectionKey("dwd","cdc-monthly-kl",Resolution.MONTHLY),
    CollectionKey("dwd","cdc-annual-kl",Resolution.ANNUAL),
)
FIXED={Resolution.TEN_MINUTE:10,Resolution.HOURLY:60}
NOMINAL={Resolution.DAILY:1440,Resolution.MONTHLY:43200,Resolution.ANNUAL:525600}
# Native units from the frozen DWD product conversion specifications.
# No canonical mapping is inferred for calendar statistics.
FIXED_UNITS = {
    "TT_10":"°C","RF_10":"%","PP_10":"hPa","FF_10":"m/s","DD_10":"°",
    "GS_10":"J/cm²","DS_10":"J/cm²","LS_10":"J/cm²","SD_10":"h",
    "RWS_10":"mm","RWS_DAU_10":"min","TT_TU":"°C","RF_TU":"%","P0":"hPa",
    "F":"m/s","D":"°","R1":"mm","SD_SO":"min","FX_911":"m/s",
    "FG_LBERG":"J/cm²","FD_LBERG":"J/cm²","ATMO_LBERG":"J/cm²",
    "V_TE010":"°C","V_TE020":"°C","V_TE050":"°C","V_TE100":"°C",
}
from .dwd_hourly_registry import F as HOURLY_EXTRA, BY_QUANTITY as HOURLY_QUANTITIES
FIXED_UNITS.update({c:f.native_unit for (_,c),f in HOURLY_EXTRA.items()})
from .dwd_10min_registry import FIELDS as EXTRA_10MIN, BY_QUANTITY as EXTRA_QUANTITIES
FIXED_UNITS.update({c:f.unit for c,f in EXTRA_10MIN.items()})
UTC=timezone.utc

def _label(day):
    return datetime.combine(day,time.min,tzinfo=UTC)

def _get_kl(url):
    parsed=urlsplit(url)
    expected=("/climate_environment/CDC/observations_germany/climate/"
              r"(?:daily|monthly|annual)/kl/historical/"
              r"(?:[a-z]+_KL_[0-9]{5}_[0-9]{8}_[0-9]{8}_hist\.zip|KL_(?:Tageswerte|Monatswerte|Jahreswerte)_Beschreibung_Stationen\.txt)?")
    if (parsed.scheme!="https" or parsed.netloc!="opendata.dwd.de"
            or parsed.query or parsed.fragment or not re.fullmatch(expected,parsed.path)):
        raise ValueError("Invalid official historical KL URL")
    from .source_acquisition import source_bytes,collect_chunks
    def download():
        with requests.get(url,timeout=(10,90),stream=True,allow_redirects=False) as response:
            if response.status_code!=200:raise ValueError(f"DWD KL HTTP status {response.status_code}")
            return collect_chunks(response.iter_content(65536),kl.MAX_ZIP,error="DWD KL download exceeds size limit")
    return source_bytes("dwd",url,None,kl.MAX_ZIP,download)


def fetch_kl_catalogue(resolution,get=_get_kl):
    metadata=legacy.parse_station_metadata(get(kl.station_list_url(resolution)))
    archives=kl.parse_index(resolution,get(kl.directory(resolution)).decode("utf-8"))
    by_id={}
    for archive in archives:
        by_id.setdefault(archive.station_id,[]).append(archive)
    rows=metadata.loc[metadata.station_id.isin(by_id)].copy()
    if rows.empty:
        raise ValueError("No matching KL stations and archives")
    rows["valid_from"]=rows.station_id.map(lambda k:min(a.start for a in by_id[k]).isoformat())
    rows["valid_to"]=rows.station_id.map(lambda k:max(a.end for a in by_id[k]).isoformat())
    rows["has_global_radiation"]=None
    rows["has_sunshine"]=None # resource support is not station sensor evidence
    rows["station_type"]="DWD CDC historical KL"
    rows["is_active"]=None
    return rows.reset_index(drop=True),archives

def _canonical_unit(name):
    if name=="total_precipitation_depth_mm":
        return "mm"
    if name in HOURLY_QUANTITIES:return HOURLY_QUANTITIES[name].unit
    if name in EXTRA_QUANTITIES:
        return "deg" if name=="wind_gust_direction_deg" else EXTRA_QUANTITIES[name].unit
    return CANONICAL_VARIABLES[name].unit

def _fixed_range(request):
    minutes=FIXED[request.station.collection.resolution]
    start,stop=pd.Timestamp(request.start_utc),pd.Timestamp(request.end_utc)
    if start!=start.floor(f"{minutes}min") or stop!=stop.floor(f"{minutes}min"):
        raise ValueError("Request must align with fixed UTC reference labels")
    return minutes,start,stop

def _calendar_range(request):
    start,stop=request.start_utc,request.end_utc
    if start.time()!=time.min or stop.time()!=time.min:
        raise ValueError("Calendar requests require midnight label boundaries")
    resolution=request.station.collection.resolution.value
    a,b=start.date(),stop.date()
    kl.period_count(resolution,a,b)
    return resolution,a,b

class DWDProviderAdapter:
    provider_id="dwd"

    def __init__(self,*,fixed_get=None,calendar_get=None,catalogue_loader=None):
        self._fixed_get=fixed_get or legacy._get
        self._calendar_get=calendar_get or _get_kl
        self._daily_get=calendar_get or daily.get
        self._calendar_products_get=calendar_get or calendar_products.get
        self._catalogue_loader=catalogue_loader
        self._catalogues={}

    def collections(self):
        return COLLECTIONS

    def bundle(self,key):
        if key not in COLLECTIONS:
            raise ValueError("Unknown DWD collection")
        if key not in self._catalogues:
            if self._catalogue_loader is not None:
                rows,archives=self._catalogue_loader(key)
            elif key.resolution in FIXED:
                rows,archives=legacy.fetch_catalogue(self._fixed_get,FIXED[key.resolution])
            elif key.resolution==Resolution.DAILY:
                rows,archives=daily.fetch_catalogue(self._daily_get)
            else:
                rows,archives=calendar_products.fetch_catalogue(key.resolution.value,self._calendar_products_get)
            if rows.station_id.astype(str).duplicated().any():
                raise ValueError("Duplicate DWD catalogue station")
            self._catalogues[key]=(rows,tuple(archives))
        return self._catalogues[key]

    def _station(self,key):
        rows,_=self.bundle(key.collection)
        matches=rows.loc[rows.station_id.astype(str)==key.native_id]
        if len(matches)!=1:
            raise ValueError("DWD station is not uniquely admitted")
        return matches.iloc[0].to_dict()

    def stations(self,collection):
        rows,_=self.bundle(collection)
        return tuple(Station(StationKey(collection,str(r.station_id)),str(r.name),
                             float(r.latitude),float(r.longitude))
                     for r in rows.itertuples(index=False))

    def _archives(self,key):
        self._station(key)
        _,archives=self.bundle(key.collection)
        return tuple(a for a in archives if a.station_id==key.native_id)

    def variables(self,station):
        files=self._archives(station)
        if not files:
            return ()
        if station.collection.resolution==Resolution.DAILY:
            out=[]
            products={a.product for a in files}
            if "kl" in products:
                out.extend(Variable(c,f.unit,Statistic(f.statistic),ReferenceRole.PROVIDER_REFERENCE,None,kl.BASE+"daily/kl/") for c,f in kl.DAILY.items())
            for p,fields in daily.FIELDS.items():
                if p not in products:continue
                for c,f in fields.items():
                    stat=Statistic.SUM if f.statistic=="sum" else Statistic.PROVIDER_DEFINED
                    out.append(Variable(daily.variable_id(p,c),f.unit,stat,ReferenceRole.PROVIDER_REFERENCE,None,daily.BASE+p+"/"))
            return tuple(out)
        if station.collection.resolution not in FIXED:
            resolution=station.collection.resolution.value
            products={a.product for a in files}
            out=[]
            if "kl" in products:
                out.extend(Variable(c,f.unit,Statistic(f.statistic),ReferenceRole.PROVIDER_REFERENCE,None,
                                    kl.BASE+resolution+"/kl/") for c,f in kl.FIELDS[resolution].items())
            for p,fields in calendar_products.FIELDS[resolution].items():
                if p not in products:continue
                out.extend(Variable(calendar_products.variable_id(p,c),f.unit,Statistic(f.statistic),
                    ReferenceRole.PROVIDER_REFERENCE,None,calendar_products.directory(resolution,p))
                    for c,f in fields.items())
            return tuple(out)
        minutes=FIXED[station.collection.resolution]
        products=legacy.available_products(files,station.native_id,minutes)
        out=[]
        for product in products:
            for field,(canonical,factor) in legacy.products_for(minutes)[product][2].items():
                extra=HOURLY_EXTRA.get((product,field)) if minutes==60 else None
                ten=EXTRA_10MIN.get(field) if minutes==10 else None
                stat=({"sample":Statistic.INSTANT,"min":Statistic.MIN,"max":Statistic.MAX,"paired_max_direction":Statistic.PAIRED_MAX_DIRECTION}.get(ten.statistic,Statistic.PROVIDER_DEFINED) if ten else Statistic.SUM if extra and extra.statistic=="sum" else Statistic.PROVIDER_DEFINED)
                out.append(Variable(product+":"+field,extra.native_unit if extra else FIXED_UNITS[field],stat,
                                    ReferenceRole.PROVIDER_REFERENCE,canonical,
                                    legacy.CDC_BASE+("10_minutes/" if minutes==10 else "hourly/")+product+"/"))
        return tuple(out)

    def coverage(self,station):
        files=self._archives(station)
        rows=[]
        for archive in files:
            # Bounds are archive/date label envelopes only, not verified UTC
            # measurement windows. No per-field completeness is inferred.
            if station.collection.resolution in FIXED:
                start=archive.start.to_pydatetime()
                stop=(archive.end+pd.Timedelta(days=1)).to_pydatetime()
            else:
                start,stop=_label(archive.start),_label(archive.end+timedelta(days=1))
            rows.append(Coverage(station,None,start,stop,Evidence.ARCHIVE,archive.url))
        for variable in self.variables(station):
            rows.append(Coverage(station,variable.native_id,None,None,Evidence.RESOURCE,
                                 variable.semantics_reference))
        return tuple(rows)

    def _selection(self,request):
        variables={v.native_id:v for v in self.variables(request.station)}
        if not set(request.variable_ids)<=variables.keys():
            raise ValueError("Unavailable native DWD variables")
        if request.quality_flag_ids:
            raise ValueError("DWD report-level quality codes are always retained; no independent flag selection")
        return tuple(variables[v] for v in request.variable_ids)

    def estimate_records(self,request):
        self._selection(request)
        if request.station.collection.resolution in FIXED:
            minutes,start,stop=_fixed_range(request)
            return int((stop-start)/pd.Timedelta(minutes=minutes))
        resolution,start,stop=_calendar_range(request)
        return kl.period_count(resolution,start,stop)

    def fetch_bound(self,request):
        station=self._station(request.station)
        files=self._archives(request.station)
        variables=self._selection(request)
        if request.station.collection.resolution in FIXED:
            minutes,start,stop=_fixed_range(request)
            columns=tuple(v.canonical_id for v in variables)
            if len(set(columns))!=len(columns):
                raise ValueError("Ambiguous legacy canonical DWD alias")
            dataset=legacy.fetch_station_dataset(station,files,start,stop-pd.Timedelta(minutes=1),
                columns,get=self._fixed_get,minutes=minutes)
            if dataset.climate_id!=f"dwd:{minutes}min:historical:{request.station.native_id}":
                raise ValueError("DWD returned climate identity mismatch")
            # All legacy flags and time diagnostics remain in the original frame.
            return BoundClimateDataset(dataset,request,tuple(FieldBinding(v,c) for v,c in zip(variables,columns)))
        resolution,start,stop=_calendar_range(request)
        if resolution=="daily" and any(":" in c for c in request.variable_ids):
            return self._fetch_daily_products(request,station,files,variables,start,stop)
        if resolution in calendar_products.RESOLUTIONS and any(":" in c for c in request.variable_ids):
            return self._fetch_calendar_products(request,station,files,variables,start,stop)
        files=tuple(a for a in files if a.product=="kl")
        from .measured_memory import checkpoint
        from .measured_progress import archive_counter
        advance=archive_counter(sum(1 for a in files if not (a.end<start or a.start>=stop)))
        merged={}
        receipts=[]
        for archive in files:
            if archive.end<start or archive.start>=stop:
                continue
            checkpoint("DWD calendar archive",32*1024**2)
            rows,receipt=kl.read_archive(archive,self._calendar_get(archive.url),
                                         request.variable_ids,start,stop)
            receipts.append(receipt)
            for label,row in rows.items():
                if label in merged and merged[label]!=row:
                    raise ValueError("Conflicting overlapping KL archives")
                merged[label]=row
            advance()
        if not merged:
            raise ValueError("No native KL records in request")
        checkpoint("DWD calendar assembly",16*1024**2+len(merged)*(128+64*len(variables)))
        data=pd.DataFrame.from_dict(merged,orient="index").sort_index()
        data.index=pd.DatetimeIndex(pd.to_datetime(data.index,utc=True),name="timestamp")
        if not np.isfinite(data[list(request.variable_ids)].to_numpy(dtype=float,na_value=np.nan)).any():
            raise ValueError("No finite selected KL observations")
        metadata={}
        for v in variables:
            field=kl.FIELDS[resolution][v.native_id]
            metadata[v.native_id]={"long_name":field.description,"unit":field.unit,
                "description":field.description,"statistic":field.statistic,
                "quality_group":field.quality_group,"aggregation_admitted":False,
                "measurement_bounds_known":False}
        data.attrs.update(canonical_native_resolution=resolution,
            canonical_analysis_resolution=resolution,canonical_frame_role="native-"+resolution,
            canonical_requested_start=_label(start).isoformat(),
            canonical_requested_end_exclusive=_label(stop).isoformat(),
            native_parameter_metadata=metadata,native_calendar_capability_only=True,
            provider_reference_label_columns=("MESS_DATUM",) if resolution=="daily" else
            ("MESS_DATUM_BEGINN","MESS_DATUM_ENDE"),
            dwd_archive_receipts=tuple(receipts),dwd_period_label_clock="calendar index; not measurement UTC",
            dwd_quality_columns=tuple(c for c in data.columns if re.fullmatch(r"QN(?:_[0-9]+)?",c)))
        dataset=CanonicalClimateDataset(
            climate_id=f"dwd:cdc-{resolution}-kl:{request.station.native_id}",
            display_name=str(station["name"])+f" — DWD {resolution}",data=data,
            location=ClimateLocation(float(station["latitude"]),float(station["longitude"]),
                float(station["elevation_m"]),str(station["name"]),str(station["state"]),
                "Germany",request.station.native_id),
            temporal=ClimateTemporalMetadata(NOMINAL[request.station.collection.resolution],
                "historical","UTC","unknown",tuple(sorted(set(data.index.year)))),
            provenance=ClimateProvenance("Deutscher Wetterdienst (DWD)",request.station.collection.collection,
                "DWD CDC historical KL ZIP",str(station["name"]),
                "\n".join(r["url"] for r in receipts),request.station.native_id,
                datetime.now(UTC).isoformat(),
                ("Native published calendar statistics; no resampling.",
                 "Original declared dates and report-level QN codes retained.",
                 "UTC index is a reference-period coordinate, not physical measurement bounds.",
                 "Annual unit and QN group dictionary corroborated by published secondary sources; no aggregation admission.",
                 "Current station coordinates do not establish historic site homogeneity.")))
        fields=tuple(FieldBinding(v,v.native_id,
                     metadata[v.native_id]["quality_group"] if metadata[v.native_id]["quality_group"] in data else None)
                     for v in variables)
        return BoundClimateDataset(dataset,request,fields)

    def _fetch_daily_products(self,request,station,files,variables,start,stop):
        """Union independent product calendars, never equate their day windows."""
        selected={}
        for v in variables:selected.setdefault(daily.product_for(v.native_id),[]).append(v.native_id)
        from .measured_progress import archive_counter
        advance=archive_counter(sum(1 for a in files if a.product in selected and not (a.end<start or a.start>=stop)))
        frames=[];receipts=[];absent=[]
        for p,codes in selected.items():
            native=[c.split(":",1)[-1] for c in codes]
            merged={}
            for a in files:
                if a.product!=p or a.end<start or a.start>=stop:continue
                from .measured_memory import checkpoint
                checkpoint("DWD daily product archive",32*1024**2)
                rows,receipt=daily.read_archive(a,self._daily_get(a.url),native,start,stop)
                receipts.append(dict(receipt,product=p))
                for label,row in rows.items():
                    if label in merged and merged[label]!=row:raise ValueError("Conflicting overlapping daily archives")
                    merged[label]=row
                advance()
            if not merged:
                absent.extend(codes);continue
            part=pd.DataFrame.from_dict(merged,orient="index").sort_index()
            part.index=pd.DatetimeIndex(pd.to_datetime(part.index,utc=True),name="timestamp")
            rename={c:daily.variable_id(p,c) for c in native}
            rename.update({c:daily.qgroup(p,c) for c in part if re.fullmatch(r"QN(?:_[0-9]+)?",c)})
            rename.update({c:(c if p=="kl" else p+":"+c) for c in ("MESS_DATUM","_declared_complete_label_period")})
            frames.append(part.rename(columns=rename))
        if not frames:raise ValueError("No native daily records in request")
        data=pd.concat(frames,axis=1).sort_index()
        if data.columns.has_duplicates:raise ValueError("Duplicate daily source columns")
        for c in absent:data[c]=np.nan
        if not any(data[c].notna().any() for c in request.variable_ids):raise ValueError("No selected daily observations")
        metadata={};categories=[]
        for v in variables:
            code=v.native_id;p=daily.product_for(code)
            if p=="kl":
                f=kl.DAILY[code];label=f.description;stat=f.statistic;quality=f.quality_group
                if code=="RSKF":categories.append(code)
            else:
                f=daily.spec(code);label=f.names[0];stat=f.statistic;quality=daily.field_qgroup(p,f)
                if stat=="category":categories.append(code)
            metadata[code]={"long_name":label,"unit":f.unit,"description":label,
                "statistic":stat,"quality_group":quality,"product":p,"aggregation_admitted":False,
                "measurement_bounds_known":False}
        qcols=tuple(c for c in data if re.fullmatch(r"(?:[a-z_]+:)?QN(?:_[0-9]+)?",c))
        data.attrs.update(canonical_native_resolution="daily",canonical_analysis_resolution="daily",
            canonical_frame_role="native-daily",canonical_requested_start=_label(start).isoformat(),
            canonical_requested_end_exclusive=_label(stop).isoformat(),native_parameter_metadata=metadata,
            native_calendar_capability_only=True,dwd_daily_products=True,dwd_daily_category_columns=tuple(categories),
            dwd_no_archive_columns=tuple(absent),provider_reference_label_columns=tuple(c for c in data if c.endswith("MESS_DATUM")),
            dwd_archive_receipts=tuple(receipts),dwd_period_label_clock="calendar index; not measurement UTC",
            dwd_quality_columns=qcols)
        dataset=CanonicalClimateDataset(climate_id=f"dwd:cdc-daily-kl:{request.station.native_id}",
            display_name=str(station["name"])+" — DWD daily",data=data,
            location=ClimateLocation(float(station["latitude"]),float(station["longitude"]),float(station["elevation_m"]),
                 str(station["name"]),str(station["state"]),"Germany",request.station.native_id),
            temporal=ClimateTemporalMetadata(1440,"historical","UTC","unknown",tuple(sorted(set(data.index.year)))),
            provenance=ClimateProvenance("Deutscher Wetterdienst (DWD)",request.station.collection.collection,
                "DWD CDC native daily product ZIPs",str(station["name"]),"\n".join(r["url"] for r in receipts),
                request.station.native_id,datetime.now(UTC).isoformat(),
                ("Original daily labels retained; no common physical observation window inferred.",
                 "Solar row archive is a separate published product, not the historical KL quality regime.",
                 "Duplicate source quantities are kept separately; missing records are not filled.",
                 "Current station coordinates do not establish historic site homogeneity.")))
        return BoundClimateDataset(dataset,request,tuple(FieldBinding(v,v.native_id,
            metadata[v.native_id]["quality_group"] if metadata[v.native_id]["quality_group"] in data else None) for v in variables))

    def _fetch_calendar_products(self,request,station,files,variables,start,stop):
        """Union native month/year labels while retaining each product's declared dates."""
        resolution=request.station.collection.resolution.value
        selected={}
        for v in variables:selected.setdefault(calendar_products.product_for(v.native_id),[]).append(v.native_id)
        from .measured_progress import archive_counter
        advance=archive_counter(sum(1 for a in files if a.product in selected and not (a.end<start or a.start>=stop)))
        frames=[];receipts=[];absent=[]
        for p,codes in selected.items():
            native=[c.split(":",1)[-1] for c in codes]
            merged={}
            for a in files:
                if a.product!=p or a.end<start or a.start>=stop:continue
                from .measured_memory import checkpoint
                checkpoint("DWD calendar product archive",32*1024**2)
                rows,receipt=calendar_products.read_archive(a,self._calendar_products_get(a.url),native,start,stop)
                receipts.append(dict(receipt,product=p))
                for label,row in rows.items():
                    if label in merged and merged[label]!=row:raise ValueError("Conflicting overlapping calendar archives")
                    merged[label]=row
                advance()
            if not merged:
                absent.extend(codes);continue
            part=pd.DataFrame.from_dict(merged,orient="index").sort_index()
            part.index=pd.DatetimeIndex(pd.to_datetime(part.index,utc=True),name="timestamp")
            rename={c:calendar_products.variable_id(p,c) for c in native}
            rename.update({c:calendar_products.qgroup(p,c) for c in part if re.fullmatch(r"QN(?:_[0-9]+)?",c)})
            rename.update({c:(c if p=="kl" else p+":"+c) for c in ("MESS_DATUM_BEGINN","MESS_DATUM_ENDE","_declared_complete_label_period")})
            frames.append(part.rename(columns=rename))
        if not frames:raise ValueError("No native calendar records in request")
        data=pd.concat(frames,axis=1).sort_index()
        if data.columns.has_duplicates:raise ValueError("Duplicate calendar source columns")
        for c in absent:data[c]=np.nan
        if not any(data[c].notna().any() for c in request.variable_ids):raise ValueError("No selected calendar observations")
        metadata={}
        for v in variables:
            code=v.native_id;p=calendar_products.product_for(code)
            if p=="kl":
                f=kl.FIELDS[resolution][code];label=f.description;stat=f.statistic;quality=f.quality_group
            else:
                f=calendar_products.spec(resolution,code);label=f.names[0];stat=f.statistic;quality=calendar_products.qgroup(p,f.quality_group)
            metadata[code]={"long_name":label,"unit":f.unit,"description":label,
                "statistic":stat,"quality_group":quality,"product":p,"aggregation_admitted":False,
                "measurement_bounds_known":False}
        qcols=tuple(c for c in data if re.fullmatch(r"(?:[a-z_]+:)?QN(?:_[0-9]+)?",c))
        data.attrs.update(canonical_native_resolution=resolution,canonical_analysis_resolution=resolution,
            canonical_frame_role="native-"+resolution,canonical_requested_start=_label(start).isoformat(),
            canonical_requested_end_exclusive=_label(stop).isoformat(),native_parameter_metadata=metadata,
            native_calendar_capability_only=True,dwd_calendar_products=True,
            dwd_no_archive_columns=tuple(absent),provider_reference_label_columns=tuple(c for c in data if c.endswith(("MESS_DATUM_BEGINN","MESS_DATUM_ENDE"))),
            dwd_archive_receipts=tuple(receipts),dwd_period_label_clock="calendar index; not measurement UTC",
            dwd_quality_columns=qcols)
        dataset=CanonicalClimateDataset(climate_id=f"dwd:cdc-{resolution}-kl:{request.station.native_id}",
            display_name=str(station["name"])+" — DWD "+resolution,data=data,
            location=ClimateLocation(float(station["latitude"]),float(station["longitude"]),float(station["elevation_m"]),
                 str(station["name"]),str(station["state"]),"Germany",request.station.native_id),
            temporal=ClimateTemporalMetadata(NOMINAL[request.station.collection.resolution],"historical","UTC","unknown",tuple(sorted(set(data.index.year)))),
            provenance=ClimateProvenance("Deutscher Wetterdienst (DWD)",request.station.collection.collection,
                "DWD CDC native calendar product ZIPs",str(station["name"]),"\n".join(r["url"] for r in receipts),
                request.station.native_id,datetime.now(UTC).isoformat(),
                ("Original calendar labels retained; no common physical observation window inferred.",
                 "Published climate indices are counts of days; snow-pack depth sums are not snowfall.",
                 "Duplicate source quantities are kept separately; missing records are not filled.",
                 "Current station coordinates do not establish historic site homogeneity.")))
        return BoundClimateDataset(dataset,request,tuple(FieldBinding(v,v.native_id,
            metadata[v.native_id]["quality_group"] if metadata[v.native_id]["quality_group"] in data else None) for v in variables))

    def fetch(self,request):
        return self.fetch_bound(request).dataset
