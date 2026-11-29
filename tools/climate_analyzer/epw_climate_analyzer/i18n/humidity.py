"""Humidity-specific physical context and explicit navigation labels."""
from .translator import tr
ANALYSES={
    "Humidity variable explorer":"humidity.analysis.explorer",
    "Psychrometric chart":"humidity.analysis.chart",
    "Moisture thresholds":"humidity.analysis.threshold",
    "Psychrometric scatter relationships":"humidity.analysis.scatter",
    "Condensation potential":"humidity.analysis.condensation",
    "Humidity persistence":"humidity.analysis.persistence",
    "Surface moisture sensitivity":"humidity.analysis.surface",
}

def analysis_label(value,locale):
    return tr(ANALYSES[value],locale=locale)

def physical_context(df,column,locale):
    from ..humidity_findings import RH,W,H,SV,RHO,P,numeric,_coincident
    from ..interpretations import _duration_hours_from_count
    from .scientific import hours
    v=numeric(df,column).dropna()
    if v.empty:return ""
    def msg(key,**values):return tr("finding.humidity."+key,locale=locale,**values)
    def duration(mask):return hours(_duration_hours_from_count(df,int(mask.sum())),locale)
    if column==RH:
        both=_coincident(df,RH,W)
        return msg("rh_joint",hours=duration((both[RH]>=80.)&(both[W]<9.))) if not both.empty else msg("rh")
    if column==W:return msg("w",hours=duration(v>10.))
    if column==H:return msg("h",hours=duration(v>55.))
    if column==SV:return msg("sv")
    if column==RHO:return msg("rho")
    if column==P:return msg("p")
    return ""
