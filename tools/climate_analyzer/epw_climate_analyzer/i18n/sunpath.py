"""E3D display-only localization of shared astronomical sun-path figures."""
import re
import numpy as np
from .translator import tr
from .solar import label as solar_label
from .explorer import calendar_label
from .wind import compass_label
from .scientific import threshold,number
from .temperature_specific import mark_specific

LABELS={
"2D sun-path diagram":"polar","Technical sun-path diagram":"technical","3D sun-path diagram":"dome",
"Colour mapped quantity":"colour","Outdoor temperature":"outdoor","Solar benefit / risk":"risk",
"Cold threshold [°C]":"cold","Hot threshold [°C]":"warm","Invert radial axis":"invert",
"Hide zero radiation values":"hide_zero","Show cube":"cube","Hour curves":"hours",
"Solar azimuth [deg]":"azimuth","Solar elevation [deg]":"elevation","Zenith angle [deg]":"zenith",
"Cold conditions":"cold_class","Intermediate conditions":"mid_class","Hot conditions":"hot_class",
"Temperature [°C]":"temperature_axis","Sky dome grid":"grid","Illustrative cube":"cube_name",
"Cube edges":"cube_edges","Compass":"compass","Azimuth":"az_short","Elevation":"el_short",
"Window shaded area":"shaded_area","Solar azimuth":"az_short","Solar elevation":"el_short","month_index":"month_index","hour_of_day":"hour_of_day",
"solar_elevation_deg":"elevation","solar_azimuth_deg":"azimuth","zenith_angle_deg":"zenith",
"Astronomical reference unavailable: site coordinates and clock are required.":"missing",
"Astronomical reference unavailable":"missing_title",
"No radiation samples remain in the active filter.":"empty",
"No measured or admitted radiation quantity is available.":"unavailable",
}
def msg(key,locale,**values):return tr("solar.sunpath."+key,locale=locale,**values)
def label(value,locale):
    # Acronyms and physical units remain the canonical international notation.
    if value in ("GHI","DHI","DNI"):return value
    if locale=="en":return value
    return msg(LABELS[value],locale) if value in LABELS else solar_label(value,locale)

def reference_caption(ref,locale):
    from ..solar import fixed_offset_timezone_name
    return msg("reference",locale,year=str(ref.year),clock=fixed_offset_timezone_name(ref.utc_offset_hours))

def note(args,locale):
    style,colour=(args+("2D","None"))[:2] if len(args)>=2 else ("2D","None")
    inverted=bool(args[2]) if len(args)>2 else False
    cold,warm=args[3:5] if len(args)>4 else (18.,26.)
    shading=args[5] if len(args)>5 else None
    parts=[msg("note_base",locale),msg({"2D":"note_inverted" if inverted else "note_polar","Technical":"note_technical","3D":"note_dome"}[style],locale)]
    if colour=="Solar benefit / risk":
        parts.append(msg("note_risk",locale,cold=threshold(cold,locale),warm=threshold(warm,locale)))
    elif colour=="Outdoor temperature":parts.append(msg("note_outdoor",locale))
    elif colour not in ("None",None):
        from .solar_explorer import quantity
        parts.append(msg("note_radiation",locale,quantity=quantity(colour,locale)))
    parts.append(msg("note_design",locale))
    if shading is not None:
        from ..shading_findings import shading_mask_interpretation
        from .shading_integration import msg as shading_msg
        parts.append(shading_mask_interpretation(shading,locale=locale))
        parts.append(shading_msg("mask_method",locale))
    return " ".join(parts)

def display(fig,locale,style,*,shading=False,inverted=False):
    from .chart_identity import freeze_chart_identity
    freeze_chart_identity(fig)
    if locale=="en":return fig
    from ..sun_path_views import MONTH_NAMES
    from ..solar_shading import MASK_CLASSES
    months={m:calendar_label(m,locale) for m in MONTH_NAMES}
    names={};axes={v:label(v,locale) for v in ("Solar azimuth [deg]","Solar elevation [deg]","Zenith angle [deg]")}
    translations={k:label(k,locale) for k in LABELS}
    translations.update({name:msg("mask"+str(i),locale) for i,(name,_) in enumerate(MASK_CLASSES)})
    # Translate only display fields. Keep customdata, coordinates, uid,
    # legendgroup, marker values, camera and all scientific metadata intact.
    for trace in fig.data:
        old=str(trace.name or "")
        group=str(trace.legendgroup or "")
        match=re.fullmatch(r"month-(\d+)",group)
        if match:
            month=MONTH_NAMES[int(match[1])-1]
            shown=months[month]
            day=msg("month_day",locale,month=shown)
            names[old]=day if old.endswith(" 21") else shown
            if trace.text is not None:
                trace.text=[day if str(v)==f"21 {month}" else shown if str(v)==month else v for v in trace.text]
            if trace.hovertemplate and trace.hovertemplate.startswith(month+" 21"):
                trace.hovertemplate=day+trace.hovertemplate[len(month)+3:]
        elif old in translations:
            names[old]=translations[old]
        elif old in ("GHI irradiation","DHI irradiation","DNI irradiation"):
            names[old]=msg("irradiation",locale,quantity=old[:3])
        if old=="Compass" and trace.text is not None:
            trace.text=[compass_label(v,locale) for v in trace.text]
        hover=getattr(trace,"hovertemplate",None)
        if hover:
            for source in sorted(translations,key=len,reverse=True):
                hover=re.sub(r"(^|<br>)"+re.escape(source)+r"(?=[ :=])",lambda m:m.group(1)+translations[source],hover)
            trace.hovertemplate=hover
        marker=getattr(trace,"marker",None)
        if marker is not None and hasattr(marker,"colorbar") and marker.colorbar.title.text:
            marker.colorbar.title.text=label(marker.colorbar.title.text,locale)
    if style=="2D" and fig.layout.polar.angularaxis.ticktext:
        fig.layout.polar.angularaxis.ticktext=[compass_label(v,locale) for v in fig.layout.polar.angularaxis.ticktext]
    if style=="Technical" and fig.layout.xaxis.ticktext:
        fig.layout.xaxis.ticktext=[str(v).split("<br>")[0]+"<br>"+solar_label(str(v).split("<br>")[1],locale) if "<br>" in str(v) else v for v in fig.layout.xaxis.ticktext]
    for ann in fig.layout.annotations or ():
        if ann.text in translations:ann.text=translations[ann.text]
    title_key="missing_title" if fig.layout.title.text=="Astronomical reference unavailable" else {"2D":"polar","Technical":"technical","3D":"dome"}[style]
    if shading:
        from .shading_integration import mask_key
        return mark_specific(fig,locale=locale,title_key="shading.integration."+mask_key(style,inverted),names=names,labels=axes)
    return mark_specific(fig,locale=locale,title_key="solar.sunpath."+title_key,names=names,labels=axes)
