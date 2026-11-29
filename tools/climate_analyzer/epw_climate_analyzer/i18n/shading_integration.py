"""E8D display-only shading catalogue and sun-path integration."""
from .translator import tr
from .shading_temporal import shown, msg as temporal_msg
from .shading_geometry import n

def msg(key,locale="en",**values):
    return tr("shading.integration."+key,locale=locale,**values)

def mask_key(style,inverted=False):
    return "technical" if style=="Technical" else "inverted" if inverted else "polar"

def calendar_title(metric,period,dimension,statistic,device,locale,threshold=80.):
    q=shown(metric,locale)
    if metric=="Shading occurrence":
        q=msg("occurrence_threshold",locale,metric=q,threshold=n(threshold,locale,0 if float(threshold).is_integer() else 1))
    stat=tr("explorer.observed_value",locale=locale) if statistic=="Observed value" else shown(statistic,locale)
    return msg("calendar",locale,metric=q,period=shown(period.capitalize(),locale),dimension=shown(dimension,locale),statistic=stat,device=shown(device,locale))

def atlas_title(d,locale):
    if d.chapter!="Shading analysis" or locale=="en":return d.title
    k,a=d.kind,d.args
    if k=="shading_sunpath":return msg(mask_key(a[0],bool(a[1])),locale)
    if k=="shading_calendar":
        statistic="Observed value" if " · Observed value · " in d.title else a[3]
        return calendar_title(a[0],a[1],a[2],statistic,a[4],locale)
    if k=="shading_profiles":return temporal_msg("profiles_title",locale,metric=shown(a[0],locale))
    if k=="shading_temporal":return msg("rose",locale,metric=shown(a[0],locale),chart=shown(a[1],locale),year=str(a[2]))
    if k in ("eligibility_map","eligibility_total") and a[0]=="shade":
        screen=tr("solar.final.protection",locale=locale)
        period=shown(a[1].capitalize(),locale)
        return msg("screen_map",locale,screen=screen,period=period,hour=shown("Hour of day",locale)) if k=="eligibility_map" else msg("screen_total",locale,screen=screen,period=period)
    keys={"shading_mask":"geometry","shading_irradiation":"irradiation","shading_orientation":"orientation","shading_geometry_sensitivity":"sensitivity"}
    if k in keys:return msg(keys[k],locale)
    if k=="threshold_sensitivity" and a[0]=="solar":
        from .shading_geometry import msg as geometry_msg
        return geometry_msg("climatic",locale)
    return d.title

def chapter_display(chapter,locale,fallback):
    return tr("nav.shading",locale=locale) if chapter=="Shading analysis" and locale!="en" else fallback

def standard_title(entry,locale):
    if locale=="en" or entry[1]!="Shading analysis":return entry[2]
    keys={"shading_energy":"standard_energy","shading_orientation":"orientation","shading_sunpath":"polar"}
    return tr("solar.final.protection",locale=locale) if entry[0]=="shade" else msg(keys[entry[0]],locale) if entry[0] in keys else entry[2]
