"""Canonical chart presentation identity; metadata only, never scientific arrays.

Capture before the first translation or user override. Preserve legacy hashes
for the original labels and honor existing partial D1 metadata.
"""
import re
IDENTITY_META="ige_i18n_chart_identity"
_AXIS=re.compile(r"^[xy]axis\d*$")

def identity_metadata(fig):
    meta=fig.layout.meta
    value=meta.get(IDENTITY_META,{}) if isinstance(meta,dict) else {}
    return value if isinstance(value,dict) else {}

def colorbar_title(fig,trace):
    ref=getattr(trace,"coloraxis",None)
    owner=getattr(fig.layout,ref,None) if ref else trace
    bar=getattr(owner,"colorbar",None)
    return str(getattr(getattr(bar,"title",None),"text",None) or "")

def canonical_axis_title(fig,key):
    return identity_metadata(fig).get("axis_titles",{}).get(key,str(getattr(fig.layout,key).title.text or ""))

def freeze_chart_identity(fig):
    if fig is None or not hasattr(fig,"layout") or not hasattr(fig,"data"):
        return fig
    raw_meta=fig.layout.meta
    # Plotly permits opaque non-mapping metadata. Never replace such user or
    # scientific metadata merely to attach presentation identity.
    if raw_meta is not None and not isinstance(raw_meta,dict):
        return fig
    meta=dict(raw_meta or {})
    if IDENTITY_META in meta:
        # Existing metadata may already have been localized; never fill its
        # missing fields from a potentially translated figure.
        return fig
    pending=meta.get("ige_i18n_explorer_presentation",{})
    canonical_title=pending.get("canonical_title") if isinstance(pending,dict) else None
    meta[IDENTITY_META]={
        "title":str(canonical_title if canonical_title is not None else fig.layout.title.text or ""),
        "trace_names":[str(t.name or "") for t in fig.data],
        "legendgroups":[str(getattr(t,"legendgroup",None) or "") for t in fig.data],
        "axis_titles":{k:str(getattr(fig.layout,k).title.text or "")
                       for k in fig.layout._props if _AXIS.fullmatch(k)},
        "colorbar_titles":[colorbar_title(fig,t) if t.type=="heatmap" else "" for t in fig.data],
    }
    fig.update_layout(meta=meta)
    return fig

def indexed_label(metadata,field,index,fallback):
    values=metadata.get(field,())
    return values[index] if index<len(values) else fallback
