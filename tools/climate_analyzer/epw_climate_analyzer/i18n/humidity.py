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


PSYCH_OPTIONS={
    "Points":"psych.points","Distribution grid":"psych.grid","Climate contour":"psych.contour",
    "Density gradient":"psych.gradient","Sparse points":"psych.sparse","Solid fill":"psych.solid","Contour only":"psych.outline",
    "All years combined":"psych.all_years","Single year":"psych.single_year","Compare selected years":"psych.compare_years",
    "Vapour pressure":"psych.vapour","Enthalpy":"quantity.enthalpy","Frequency":"psych.frequency",
}
def psych_option(value,locale):
    from .explorer import option_label
    return tr(PSYCH_OPTIONS[value],locale=locale) if value in PSYCH_OPTIONS else option_label(value,locale)

def psych_display(fig,locale,axes,representation):
    if locale=="en":return fig
    from .temperature_specific import mark_specific
    from .explorer import calendar_label
    labels={k:tr(v,locale=locale) for k,v in {
        "Dry-bulb temperature [°C]":"psych.axis_t",
        "Moisture content d [g/kg dry air]":"psych.axis_d",
        "Enthalpy i [kJ/kg dry air]":"psych.axis_i",
        "Climate data":"psych.climate_data","Distribution":"psych.distribution",
        "Month":"explorer.month","Year":"explorer.year","Zones":"psych.zones",
        "Frequency [h]":"psych.frequency_h",
    }.items()}
    names={str(t.name):calendar_label(str(t.name),locale) for t in fig.data if t.name}
    for name in names:
        if name in labels:names[name]=labels[name]
    return mark_specific(fig,locale=locale,title_key="psych.title",
        title_values={"axes":axes,"representation":psych_option(representation,locale)},
        names=names,labels=labels)

def psych_finding(paired,high_w,high_h,caption,locale):
    from .scientific import hours,number
    from .formatting import format_number
    from ..humidity_findings import W
    axes=tr("finding.psych.axes_id" if "i-d" in caption else "finding.psych.axes_td",locale=locale)
    view="contour" if "climate zone" in caption or "contour" in caption else "grid" if "distribution grid" in caption else "points"
    return " ".join((tr("finding.psych.summary",locale=locale,axes=axes,
        count=format_number(len(paired),locale=locale,decimals=0,grouping=True),
        low=number(paired[W].min(),locale),high=number(paired[W].max(),locale),
        high_w=hours(high_w,locale),high_h=hours(high_h,locale)),
        tr("finding.psych."+view,locale=locale),tr("finding.psych.overlay",locale=locale)))
