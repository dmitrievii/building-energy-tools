"""E3A solar presentation. Canonical controls, arrays and physical planes stay unchanged."""
from .translator import tr
from .explorer import option_label,calendar_label
from .temperature_specific import mark_specific
from .wind import compass_label
from .scientific import number,threshold

LABELS={
    "Analysis type": "common.analysis_type",
    "Aggregation": "common.aggregation",
    "Chart type": "explorer.chart_type",
    "Solar, radiation and façade analysis": "solar.heading",
    "Radiation variable explorer": "solar.analysis.explorer",
    "Monthly radiation": "solar.analysis.monthly",
    "Radiation totals": "solar.analysis.totals",
    "Sun path": "solar.analysis.sunpath",
    "Radiation by façade orientation": "solar.analysis.facade",
    "Façade solar × outdoor temperature": "solar.analysis.facade_temp",
    "Orientation-tilt heatmap": "solar.analysis.tilt",
    "Cooling-risk solar hours": "solar.analysis.cooling",
    "Reference solar protection screening": "solar.analysis.protection",
    "Solar scatter relationships": "solar.analysis.scatter",
    "Sky radiation distribution": "solar.analysis.sky",
    "Radiation basis": "solar.basis",
    "Source radiation": "solar.source",
    "Surface irradiation (POA)": "solar.poa",
    "Surface tilt [deg]": "solar.tilt",
    "Surface azimuth [deg]": "solar.azimuth",
    "Custom azimuth [deg]": "solar.custom_azimuth",
    "Surface orientation": "solar.orientation",
    "Bar chart": "solar.bar",
    "Line chart": "solar.line",
    "Monthly rose": "solar.monthly_rose",
    "Solar rose": "solar.rose",
    "Rose style": "solar.rose_style",
    "Sectors": "solar.sectors",
    "Lines": "solar.lines",
    "Radiation quantity": "solar.quantity",
    "Diffuse radiation fraction": "solar.fraction",
    "Total POA": "solar.total_poa",
    "Direct": "solar.direct",
    "Sky diffuse": "solar.sky_diffuse",
    "Ground-reflected": "solar.ground_reflected",
    "North": "solar.north",
    "North-East": "solar.northeast",
    "East": "solar.east",
    "South-East": "solar.southeast",
    "South": "solar.south",
    "South-West": "solar.southwest",
    "West": "solar.west",
    "North-West": "solar.northwest",
    "Horizontal": "solar.horizontal",
    "Custom": "solar.custom",
    "No solar irradiation observations are available in the selected interval.": "solar.empty",
    "Select at least one radiation quantity.": "solar.select_quantity",
    "Select at least one surface and one radiation quantity.": "solar.select_surface",
    "At zero tilt, orientation has no effect.": "solar.zero_tilt",
    "Rose year": "solar.rose_year",
    "Many series make the monthly rose difficult to read. Consider fewer radiation quantities or orientations, or use the bar or line chart.": "solar.rose_many",
    "Monthly irradiation values": "solar.monthly_table",
    "Numerical irradiation components and custom orientation": "solar.facade_table",
    "Inspect custom azimuth": "solar.inspect_azimuth",
    "Irradiation [kWh/m²]": "solar.irradiation_axis",
    "Flat roof": "solar.flat_roof",
    "Flat roof (0° tilt): no complete radiation observations.": "solar.flat_empty",
    "calendar profile": "solar.calendar_profile",
    "No valid façade irradiation totals are available for comparison.": "solar.facade_empty",
    "undefined": "solar.undefined",
    "Displayed irradiation labels": "solar.displayed_labels",
    "Component": "solar.component",
    "Azimuth [°]": "solar.azimuth_axis",
    "Cold outdoor temperature [°C]": "solar.cold",
    "Hot outdoor temperature [°C]": "solar.hot",
    "Cold threshold must not exceed hot threshold.": "solar.invalid_thresholds",
    "This chart calculates many plane-of-array irradiation variants.": "solar.tilt_wait",
    "Orientation sensitivity curves": "solar.tilt_curves",
    "Outdoor temperature threshold [°C]": "solar.temp_threshold",
    "Horizontal irradiance threshold [W/m²]": "solar.ghi_threshold",
    "Solar chart families are being localized in stages; unqualified diagram text retains its canonical language.": "solar.analysis_partial",
    "Global horizontal radiation": "quantity.global_horizontal_irradiation",
    "Direct normal radiation": "quantity.direct_normal_irradiation",
    "Diffuse horizontal radiation": "quantity.diffuse_horizontal_irradiation",
    "Global horizontal irradiation": "quantity.global_horizontal_irradiation",
    "Direct normal irradiation": "quantity.direct_normal_irradiation",
    "Diffuse horizontal irradiation": "quantity.diffuse_horizontal_irradiation",
    "Direct POA": "solar.direct",
    "Sky diffuse POA": "solar.sky_diffuse",
    "Ground-reflected POA": "solar.ground_reflected",
    "GHI": "quantity.global_horizontal_irradiation",
    "DHI": "quantity.diffuse_horizontal_irradiation",
    "DNI": "quantity.direct_normal_irradiation"
}
def msg(key,locale,**values):
    return tr("solar."+key,locale=locale,**values)

def label(value,locale):
    if locale=="en" or not isinstance(value,str):return value
    key=LABELS.get(value)
    if key:return tr(key,locale=locale)
    if value.startswith("Custom "):return msg("custom",locale)+value[6:]
    for suffix in (" [kWh/m²]"," [Wh/m²]"," [W/m²]"):
        if value.endswith(suffix):return label(value[:-len(suffix)],locale)+suffix
    return option_label(value,locale)

def series_label(value,locale):
    if " · " in value:return " · ".join(label(v,locale) for v in value.split(" · "))
    if value.endswith(")") and " (" in value:
        q,s=value[:-1].split(" (",1)
        return label(q,locale)+" ("+label(s,locale)+")"
    return label(value,locale)

def monthly_note(fig,locale):
    surface=(fig.layout.meta or {}).get("measurement_basis")=="surface"
    return msg("monthly_surface_note" if surface else "monthly_source_note",locale)

def monthly_display(fig,locale):
    if locale=="en":return fig
    meta=fig.layout.meta or {}
    surface=meta.get("measurement_basis")=="surface"
    title=str(fig.layout.title.text or "")
    prefix="Monthly surface irradiation" if surface else "Monthly source irradiation"
    suffix=title[len(prefix):] if title.startswith(prefix) else ""
    import re
    suffix=re.sub(r"tilt ([0-9.]+)°",lambda m:msg("tilt_short",locale,value=threshold(float(m[1]),locale)),suffix)
    suffix=suffix.replace("calendar profile",msg("calendar_profile",locale))
    names={str(t.name or ""):series_label(str(t.name or ""),locale) for t in fig.data}
    if meta.get("month_sectors"):
        angular=fig.layout.polar.angularaxis
        if angular.ticktext is not None:angular.ticktext=[calendar_label(v,locale) for v in angular.ticktext]
        # Preserve the canonical monthly customdata. Local month labels are
        # presentation-only hover text, including the line closure vertex.
        for trace in fig.data:
            if trace.customdata is not None:
                trace.hovertext=[calendar_label(str(v),locale) for v in trace.customdata]
                trace.hovertemplate=str(trace.hovertemplate or "").replace("%{customdata}","%{hovertext}")
    return mark_specific(fig,locale=locale,title_key="solar.monthly_surface_title" if surface else "solar.monthly_source_title",
                         title_values={"suffix":suffix},names=names,labels={"Irradiation [kWh/m²]":msg("irradiation_axis",locale),"Month":option_label("Month",locale)})

def facade_display(fig,locale):
    if locale=="en":return fig
    tilt=float((fig.layout.meta or {}).get("tilt_deg",90.))
    names={str(t.name or ""):label(str(t.name or ""),locale) for t in fig.data}
    directions=("N","NE","E","SE","S","SW","W","NW")
    shown=[compass_label(v,locale) for v in directions]
    if (fig.layout.meta or {}).get("compass_polar"):
        fig.layout.polar.angularaxis.ticktext=shown
        for annotation in fig.layout.annotations or ():
            annotation.text=str(annotation.text).replace("Flat roof",msg("flat_roof",locale))
    else:
        fig.update_xaxes(tickmode="array",tickvals=list(directions),ticktext=shown)
    for trace in fig.data:
        raw=getattr(trace,"customdata",None)
        if raw is not None and len(raw):
            trace.hovertext=[label(str(row[0]),locale) for row in raw]
            h=str(trace.hovertemplate or "").replace("%{customdata[0]}","%{hovertext}")
            for old in ("Total POA","Sky diffuse","Ground-reflected","Direct"):
                h=h.replace(old+":",label(old,locale)+":")
            trace.hovertemplate=h
    return mark_specific(fig,locale=locale,title_key="solar.facade_title",
                         title_values={"tilt":msg("tilt_short",locale,value=threshold(tilt,locale))},
                         names=names,labels={"Surface orientation":msg("orientation",locale),"Irradiation [kWh/m²]":msg("irradiation_axis",locale)})


def tilt_display(fig,locale):
    if locale=="en":return fig
    import re
    names={}
    for trace in fig.data:
        old=str(trace.name or "")
        match=re.fullmatch(r"([0-9.]+)° tilt",old)
        if match:names[old]=msg("tilt_short",locale,value=threshold(float(match[1]),locale))
    labels={k:msg(v,locale) for k,v in {"Surface azimuth [deg]":"surface_azimuth_axis","Azimuth [deg]":"surface_azimuth_axis","Surface azimuth [°]":"surface_azimuth_axis","Surface tilt [deg]":"tilt_axis","Tilt [deg]":"tilt_axis","Irradiation [kWh/m²]":"irradiation_axis"}.items()}
    if fig.layout.xaxis.ticktext is not None:
        fig.layout.xaxis.ticktext=[str(v).rsplit(" ",1)[0]+" "+compass_label(str(v).rsplit(" ",1)[-1],locale) if " " in str(v) else v for v in fig.layout.xaxis.ticktext]
    for trace in fig.data:
        if trace.hovertemplate:
            for k,v in labels.items():trace.hovertemplate=trace.hovertemplate.replace(k,v)
    return mark_specific(fig,locale=locale,title_key="solar.tilt_title",names=names,labels=labels)

def facade_temperature_display(fig,locale,cold,hot):
    if locale=="en":return fig
    names={f"Outdoor T < {cold:g} °C":msg("facade_temp_cold",locale,value=threshold(cold,locale)),
           f"Outdoor T > {hot:g} °C":msg("facade_temp_hot",locale,value=threshold(hot,locale)),
           f"{cold:g}–{hot:g} °C":f"{threshold(cold,locale)}–{threshold(hot,locale)} °C",
           "Unknown temperature":msg("facade_temp_unknown",locale)}
    directions=("N","NE","E","SE","S","SW","W","NW")
    fig.update_xaxes(tickmode="array",tickvals=list(directions),ticktext=[compass_label(d,locale) for d in directions])
    return mark_specific(fig,locale=locale,title_key="solar.facade_temp_title",names=names,labels={"Façade surface azimuth":msg("facade_temp_axis",locale),"Unobstructed selected-period irradiation [kWh/m²]":msg("facade_temp_energy",locale)})

def facade_temperature_display_table(table,locale,cold,hot):
    if locale=="en":return table
    out=table.copy()
    out["orientation"]=out["orientation"].map(lambda v:label(v,locale))
    out["direction"]=out["direction"].map(lambda v:compass_label(v,locale))
    units=" [kWh/m²]"
    labels={"orientation":msg("orientation",locale),"direction":msg("facade_temp_axis",locale),"azimuth_deg":msg("azimuth_axis",locale),
            "cold_kwh_m2":msg("facade_temp_cold",locale,value=threshold(cold,locale))+units,
            "intermediate_kwh_m2":f"{threshold(cold,locale)}–{threshold(hot,locale)} °C"+units,
            "hot_kwh_m2":msg("facade_temp_hot",locale,value=threshold(hot,locale))+units,
            "unknown_temperature_kwh_m2":msg("facade_temp_unknown",locale)+units,"total_kwh_m2":msg("total_poa",locale)+units,
            "hot_share_pct":msg("hot_share",locale),"valid_irradiation_intervals":msg("valid_irradiation_records",locale),
            "coincident_temperature_intervals":msg("paired_temperature_records",locale)}
    return out.rename(columns=labels)

def screen_display(fig,locale,scatter=False):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    if locale=="en":return fig
    labels={"Period":msg("period_axis",locale),"hours":msg("hours_axis",locale),"Dry-bulb temperature [°C]":msg("temperature_axis",locale),"GHI [Wh/m²]":msg("ghi_interval_axis",locale),"month_index":option_label("Month",locale)}
    if scatter:
        labels.update({"dry_bulb_temperature_c":msg("temperature_axis",locale),"global_horizontal_radiation_wh_m2":msg("ghi_interval_axis",locale)})
    if scatter and fig.layout.coloraxis.colorbar.title.text=="month_index":
        fig.layout.coloraxis.colorbar.title.text=option_label("Month",locale)
    for trace in fig.data:
        if trace.hovertemplate:
            for k,v in labels.items():trace.hovertemplate=trace.hovertemplate.replace(k+"=",v+"=")
    return mark_specific(fig,locale=locale,title_key="solar.scatter_title" if scatter else "solar.screen_title",labels=labels)
