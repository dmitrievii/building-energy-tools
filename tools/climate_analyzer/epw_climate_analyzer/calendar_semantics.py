"""Evidence-aware census of provider-native calendar variables.

The daily hints are based on the published metadata mirror, not a live receipt.
No annual mapping is inferred from the daily name, and no rule is admitted.
"""
from dataclasses import dataclass
from types import MappingProxyType

DAILY_MIRROR = "https://zamg-explorer.legner.me/klima-v2-1d/parameters/"
DAILY_SOURCE = "https://data.hub.geosphere.at/en/dataset/klima-v2-1d"
ANNUAL_SOURCE = "https://data.hub.geosphere.at/en/dataset/klima-v2-1y"


@dataclass(frozen=True)
class SemanticHint:
    unit: str
    kind: str
    operator: str | None
    constraint: str


HINTS = MappingProxyType({
    "tl_mittel": SemanticHint("°C","mean","weighted_mean","Historical weighting convention required"),
    "tlmin": SemanticHint("°C","minimum","min","Compatible daily extreme windows required"),
    "tlmax": SemanticHint("°C","maximum","max","Compatible daily extreme windows required"),
    "rr": SemanticHint("mm","accumulated_precipitation","sum","24-hour observation-window partition required; not liquid-only"),
    "cglo_j": SemanticHint("J/cm²","accumulated_irradiation","sum","Documented nonoverlapping irradiation windows required"),
    "so_h": SemanticHint("h","duration","sum","Documented sunshine definition and windows required"),
    "sh": SemanticHint("cm","state",None,"Snow depth is not additive"),
    "sh_manu": SemanticHint("cm","state",None,"Manual snow depth is not additive"),
    "shneu_manu": SemanticHint("cm","fresh_snow",None,"Verify accumulation convention before reduction"),
    "ffx": SemanticHint("m/s","maximum","max","Compatible gust definition and windows required"),
    "gew": SemanticHint("bool","event_indicator","count_true","Binary definition and complete day coverage required"),
    "nebel": SemanticHint("bool","event_indicator","count_true","Binary definition and complete day coverage required"),
    "zeitx": SemanticHint("hhmm","paired_event_time",None,"Preserve time paired with extreme; not numeric average"),
    "tl_i": SemanticHint("°C","scheduled_state",None,"Preserve historical observation-time convention"),
    "tl_ii": SemanticHint("°C","scheduled_state",None,"Preserve historical observation-time convention"),
    "tl_iii": SemanticHint("°C","scheduled_state",None,"Preserve historical observation-time convention"),
    "rf_mittel": SemanticHint("%","mean","weighted_mean","Provider humidity weighting required"),
    "p_mittel": SemanticHint("hPa","mean","weighted_mean","Provider pressure weighting required"),
    "vv_mittel": SemanticHint("m/s","mean","weighted_mean","Provider wind weighting required"),
})


def _unit(value):
    return str(value or "").strip().casefold().replace(" ","")


def census(resource_id, parameters):
    """Enumerate all live metadata fields, including flags and unknowns.

    parameters is the existing GeoSphere parse_parameters mapping.
    The input snapshot must be saved independently by the census caller.
    """
    if resource_id not in ("klima-v2-1d","klima-v2-1y","klima-v2-1m"):
        raise ValueError("Unsupported calendar census resource")
    rows=[]
    for native, p in sorted(parameters.items()):
        unit=str(p.unit or "")
        hint=HINTS.get(native) if resource_id=="klima-v2-1d" else None
        flag=native.endswith("_flag")
        matches=hint is not None and _unit(unit)==_unit(hint.unit)
        categorical=_unit(unit) in ("code","bool","hhmm","beaufort")
        rows.append({
            "resource":resource_id,"native_id":native,"unit":unit,
            "long_name":p.long_name,"description":p.description,
            "code_list_ref":p.code_list_ref,
            "quality_flag":native+"_flag" if native+"_flag" in parameters else None,
            "kind":"quality_flag" if flag else hint.kind if matches else "categorical_or_event" if categorical else "unclassified",
            "candidate_operator":hint.operator if matches and not flag else None,
            "constraint":hint.constraint if matches and not flag else "Provider definition and live evidence required",
            "evidence":"mirrored_daily_definition" if matches else "metadata_only",
            "reference":DAILY_MIRROR if matches else DAILY_SOURCE if resource_id=="klima-v2-1d" else ANNUAL_SOURCE if resource_id=="klima-v2-1y" else "https://data.hub.geosphere.at/en/dataset/klima-v2-1m",
            "scientific_admission":False,
        })
    return rows
