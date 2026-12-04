"""Lossless metadata census: candidate correspondence is never an admission."""
from hashlib import sha256
import json
from collections.abc import Mapping


def fingerprint(record):
    return sha256(json.dumps(record,sort_keys=True,ensure_ascii=False,
                             separators=(",",":"),allow_nan=False).encode("utf-8")).hexdigest()


def parameter_census(resource, metadata):
    raw=metadata.get("parameters")
    if not isinstance(raw,list) or not raw:
        raise ValueError("Missing provider parameter catalogue")
    by_id={}
    for item in raw:
        if not isinstance(item,Mapping):
            raise ValueError("Invalid parameter record")
        native=item.get("name")
        if not isinstance(native,str) or not native or native.strip()!=native or native in by_id:
            raise ValueError("Missing, malformed or duplicate provider parameter identity")
        by_id[native]=dict(item)
    rows=[]
    for native,item in sorted(by_id.items()):
        flag=native+"_flag"
        flag_record=by_id.get(flag)
        rows.append({
            "resource":resource,"native_id":native,
            "unit":str(item.get("unit") or ""),
            "long_name":str(item.get("long_name") or item.get("desc") or ""),
            "description":str(item.get("description") or ""),
            "code_list_ref":str(item.get("code_list_ref") or ""),
            "metadata_sha256":fingerprint(item),
            "is_quality_flag":native.endswith("_flag"),
            "matching_flag":flag if flag_record is not None else None,
            "matching_flag_is_code":bool(flag_record and str(flag_record.get("unit","")).strip().lower()=="code"),
            "statistic":"unreviewed",
            "aggregation_admitted":False,
            "measurement_bounds_known":False,
            "raw_parameter":item,
        })
    return rows


def candidate_correspondences(censuses):
    """Same native ID and unit identify review candidates, not equal semantics."""
    groups={}
    for rows in censuses:
        for row in rows:
            if row["is_quality_flag"] or not row["unit"]:
                continue
            groups.setdefault((row["native_id"],row["unit"]),[]).append({
                "resource":row["resource"],"metadata_sha256":row["metadata_sha256"]})
    return [{"native_id":name,"unit":unit,"members":members,
             "aggregation_admitted":False,"reason":"Requires statistical and temporal definition review"}
            for (name,unit),members in sorted(groups.items())
            if len({member["resource"] for member in members})>1]
