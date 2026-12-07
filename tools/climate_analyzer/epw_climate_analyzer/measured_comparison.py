"""R2.35C: measured comparison basket and explicit temporal comparability.

Only normalized physical fields are owned by the basket, never full source
datasets. Published-label juxtaposition is not physical equivalence.
"""
from dataclasses import dataclass,replace
import os
import numpy as np
import pandas as pd
from . import measured_science as science
from .byte_cache import estimate_bytes,MIB
from .geosphere import resource_spec

KEY="_r235c_measured_basket"
# Dynamic spreadsheet-style source identities; no three-source limit.
def slot_id(n):
    if n<0:raise ValueError("Invalid comparison slot")
    result=""
    n+=1
    while n:
        n,r=divmod(n-1,26)
        result=chr(65+r)+result
    return result

def valid_slot(slot):
    return isinstance(slot,str) and slot.isascii() and slot.isalpha() and slot.isupper() and len(slot)<=6

def slots(state):
    records=basket(state)
    n=0
    while slot_id(n) in records:n+=1
    return tuple(sorted((*records,slot_id(n)),key=lambda k:(len(k),k)))
BUDGET=48*MIB
DRAFTS='_r235q_comparison_draft_history'
MAX_DRAFTS_PER_SLOT=8

def enabled():
    return science.enabled() and os.environ.get("IGE_R235C_COMPARE")=="1"

@dataclass(frozen=True)
class Entry:
    station:str
    name:str
    provider:str
    collection:str
    source_reference:str
    fields:tuple
    refused:tuple
    observation_coverage:dict|None=None

def _compact(f):
    v=f.values.copy()
    v.attrs.clear()
    bounds=None if f.bounds is None else f.bounds.copy()
    if bounds is not None:bounds.attrs.clear()
    return replace(f,values=v,bounds=bounds)

def _at_fixed(dataset):
    a=dataset.data.attrs;binding=a.get("r235_provider_binding",{})
    resource=binding.get("collection")
    if resource not in ("klima-v2-10min","klima-v2-1h"):return {},{}
    if binding.get("station_id")!=dataset.location.station_id:
        raise ValueError("GeoSphere station binding mismatch")
    specs=resource_spec(resource).field_by_provider
    from .geosphere_extra_fields import EXTRA
    extras=EXTRA.get(resource,{})
    out={};refused={}
    for b in binding["fields"]:
        code=b["native_id"];q=b["output_column"]
        spec=specs.get(code)
        if spec is None or spec.canonical_name!=q or q not in science.GROUPS or q not in dataset.data:
            refused[code]="No exact fixed-cadence binding"
            continue
        # The existing builder has already converted source units. A source
        # state/mean description is not proof of a physical averaging window.
        stat={"minimum":"min","maximum":"max","sum":"sum","duration":"sum",
              "paired with maximum gust":"paired_max_direction",
              "mean irradiance converted to interval irradiation":"sum"}.get(spec.interval_semantics,"provider_reference_value")
        if code in extras:
            e=extras[code]
            stat={"provider_defined":"provider_reference_value"}.get(e.statistic,e.statistic)
        out[code]=science._field(code,q,stat,binding["resolution"],
              "GeoSphere provider reference labels; exact common windows not asserted",
              dataset.data[q],evidence=spec.description+"; "+spec.interval_semantics)
    return out,refused

def entry(dataset):
    if dataset.temporal.calendar_mode!="historical":
        raise ValueError("Measured historical dataset required")
    f=dataset.data;a=f.attrs
    if a.get("r233c3_native_only"):
        provider="meteoswiss:"+a["network"]
    elif dataset.climate_id.startswith("dwd:"):provider="dwd"
    elif dataset.climate_id.startswith("geosphere:"):provider="geosphere"
    else:raise ValueError("Unadmitted measured provider")
    if provider=="geosphere" and a.get("r235_provider_binding",{}).get("resolution") in ("10min","hourly"):
        fields,refused=_at_fixed(dataset)
    else:fields,refused=science.fields(dataset)
    from .measured_memory import checkpoint,analysis_bytes
    checkpoint("Measured comparison source copy",analysis_bytes(len(dataset.data),len(fields)))
    fields=tuple(_compact(v) for v in fields.values() if v.values.notna().any())
    if not fields:raise ValueError("No qualified numeric physical fields in selection")
    station=provider+":"+str(dataset.location.station_id)
    return Entry(station,dataset.display_name,provider,dataset.provenance.dataset,
                 dataset.provenance.source_reference,fields,tuple(refused.items()),
                 a.get("r238_observation_coverage"))

def visit_draft(state,slot,provider,station):
    from .measured_session import request_prefix
    if not valid_slot(slot):raise ValueError("Invalid comparison slot")
    owner="r235c_"+slot+"_"+request_prefix(provider,station)
    history=dict(state.get(DRAFTS,{}))
    entries=[x for x in history.get(slot,()) if x!=owner]+[owner]
    for expired in entries[:-MAX_DRAFTS_PER_SLOT]:
        for key in list(state.keys()):
            if isinstance(key,str) and key.startswith(expired+"_"):
                state.pop(key,None)
    history[slot]=tuple(entries[-MAX_DRAFTS_PER_SLOT:])
    state[DRAFTS]=history

def basket(state):
    return dict(state.get(KEY,{}))

def put(state,slot,record,budget=BUDGET):
    if not valid_slot(slot) or not isinstance(record,Entry):raise ValueError("Invalid comparison slot")
    updated=basket(state);updated[slot]=record
    n=estimate_bytes((updated,state.get("comparison_climate_payloads",[])))
    if n is None or n>budget:
        raise ValueError("Comparison memory admission refused; reduce interval or variables")
    state[KEY]=updated
    return n

def remove(state,slot):
    updated=basket(state);updated.pop(slot,None);state[KEY]=updated
    history=dict(state.get(DRAFTS,{}));history.pop(slot,None);state[DRAFTS]=history

def choices(entries):
    """Intersection of quantity, physical unit and native resolution.
    Do not merge ambiguous aliases or silently reduce temporal resolution.
    """
    if len(entries)<2:return ()
    def keys(e):
        return {(f.quantity,f.unit,f.resolution) for f in e.fields if f.values.notna().any()}
    return tuple(sorted(set.intersection(*(keys(e) for e in entries.values()))))

def options(record,key):
    return tuple(f for f in record.fields if (f.quantity,f.unit,f.resolution)==key)

def _same_method(records,fields):
    # No cross-provider scientific equivalence is inferred from common units
    # or coincident nominal timestamps. Even within a provider, differing
    # networks/collections or native codes may have different methods.
    return len({(e.provider,e.collection,f.code,f.statistic,f.reference,f.calendar)
                for e,f in zip(records,fields)})==1

def align(entries,selected,key):
    if len(entries)<2 or set(entries)!=set(selected):raise ValueError("At least two loaded slots required")
    if key not in choices(entries):raise ValueError("Incompatible quantity, unit or native resolution")
    slots=tuple(sorted(entries,key=lambda k:(len(k),k)))
    fields=[]
    for slot in slots:
        candidates=[f for f in options(entries[slot],key) if f.code==selected[slot]]
        if len(candidates)!=1:raise ValueError("Ambiguous or invalid field selection")
        fields.append(candidates[0])
    # Reference labels are UTC coordinates, not necessarily observation windows.
    series=[f.values.rename(k).sort_index() for k,f in zip(slots,fields)]
    from .measured_memory import checkpoint
    checkpoint("Comparison alignment",32*MIB+sum(len(v) for v in series)*(80+24*len(series)))
    joined=pd.concat(series,axis=1,join="outer").sort_index()
    present=pd.DataFrame({k:joined.index.isin(v.index) for k,v in zip(slots,series)},index=joined.index)
    common=joined.loc[present.all(axis=1)]
    common_valid=common.dropna(how="any")
    # Keep common label rows with missing values, so gaps remain explicit.
    equal_method=_same_method([entries[k] for k in slots],fields)
    exact=False
    if equal_method and not any(f.native_only for f in fields) and len({f.calendar for f in fields})==1 and key[2] in ("10min","hourly") and fields[0].statistic in ("mean","sum","min","max") and not common_valid.empty:
        try:
            # Require independently qualified aligned physical intervals, not
            # just a label collision or a date-bucket approximation.
            for f in fields:science.exact_hourly(f)
            bounds=[f.bounds.loc[common_valid.index,["start","end"]] for f in fields]
            exact=all(b.equals(bounds[0]) for b in bounds[1:])
        except (ValueError,KeyError,AttributeError):exact=False
    coverage=pd.DataFrame([{
        "slot":k,"station":entries[k].station,"source_code":f.code,"statistic":f.statistic,
        "reference":f.reference,"labels":len(v),"valid":int(v.notna().sum()),
        "common_labels":len(common),"valid_on_common_labels":int(common[k].notna().sum()),
        "joint_valid_labels":len(common_valid)} for k,f,v in zip(slots,fields,series)])
    return {"series":joined,"common":common,"joint":common_valid,"coverage":coverage,
            "exact":exact,"same_method":equal_method,"fields":tuple(fields)}

def differences(result,reference):
    if not result["exact"]:raise ValueError("Physical and method equivalence not established")
    joint=result["joint"]
    if reference not in joint:raise ValueError("Unknown reference slot")
    return joint.drop(columns=reference).sub(joint[reference],axis=0)

def empirical(values):
    v=pd.to_numeric(values,errors="coerce").dropna().sort_values(ascending=False)
    return np.arange(1,len(v)+1,dtype=float)*100/max(len(v),1),v.to_numpy()
