"""R2.44D: source-neutral loaded-variable inventory and overlay selection.

Only exact same-cadence, same-coordinate, same-value aliases share a selector.
Reference records always retain their own statistics, native code and export.
Alternate physical aggregation is admitted only by the already-prepared
canonical interval frame, never by inference from a reference record.
"""
from collections import Counter
import numpy as np
import pandas as pd
from .measured_variable_table import Row,field_row,name,stat
from .measured_parameter_order import physical_key
from .i18n import get_locale
from . import universal_overlay as u

TEXT={
 "en":("Loaded variables","Variable","Unit","Statistic / basis","Source code","Canonical analysis","Available series","Native and calculated quantities share this selector. Choose a series below; its available resolutions depend on its data.","Canonical interval aggregation uses the existing qualified physical frame; Native preserves the source records."),
 "de":("Geladene Größen","Größe","Einheit","Statistik / Basis","Quellcode","Kanonische Analyse","Verfügbare Reihen","Original- und berechnete Größen in einer Auswahl. Die möglichen Auflösungen hängen von der jeweiligen Reihe ab.","Kanonische Intervallaggregation nutzt den bereits qualifizierten physikalischen Datensatz; Originalauflösung erhält die Quellwerte."),
 "es":("Variables cargadas","Variable","Unidad","Estadística / base","Código de origen","Análisis canónico","Series disponibles","Variables originales y calculadas en una selección. Las resoluciones dependen de la serie elegida.","La agregación canónica usa los intervalos físicos ya calificados; la resolución original conserva los registros de origen."),
 "ru":("Загруженные величины","Величина","Ед. изм.","Статистика / основа","Код источника","Канонический анализ","Доступные ряды","Исходные и расчётные величины в одном селекторе. Доступные разрешения зависят от выбранного ряда.","Каноническая агрегация использует уже квалифицированные физические интервалы; исходное разрешение сохраняет наблюдения."),
}

def labels(state):
    return TEXT.get(get_locale(state),TEXT["en"])

def _same_values(frame,column,field):
    # No large temporary vector or join; compare exact coordinates and chunks.
    if not frame.index.equals(field.values.index):return False
    for i in range(0,len(frame),8192):
        a=pd.to_numeric(frame[column].iloc[i:i+8192],errors="coerce").to_numpy(dtype=float,na_value=np.nan)
        b=pd.to_numeric(field.values.iloc[i:i+8192],errors="coerce").to_numpy(dtype=float,na_value=np.nan)
        if not np.array_equal(a,b,equal_nan=True):return False
    return True

def overlay_choices(frame,standard,references):
    """Return unique options, hidden physical aliases and deterministic order.

    Never remove independent native identities, including multiple statistics
    with one canonical quantity. Calendar reference fields remain locked.
    """
    aliases={}
    cadence={10:"10min",60:"hourly"}.get(frame.attrs.get("canonical_native_interval_minutes"))
    counts=Counter((s[3].quantity,s[3].unit) for s in references.values())
    kept={}
    for label,(column,unit) in standard.items():
        matches=[key for key,(_,_,_,f) in references.items()
                 if (f.quantity,f.unit)==(column,unit) and f.statistic!="category"
                 and not f.native_only and cadence==f.resolution
                 and counts[(column,unit)]==1 and _same_values(frame,column,f)]
        if len(matches)==1:
            aliases[matches[0]]=(label,column,unit)
        else:
            kept[label]=(column,unit)
    ordered=sorted(kept,key=lambda k:physical_key(Row(k,kept[k][1],kept[k][0],"",k)))
    return kept,aliases,[*references,*ordered]

def default_choices(available,references,preferred):
    """Loaded native variables first; preserve established EPW preference."""
    return list(dict.fromkeys([*references,*(k for k in preferred if k in available),*available]))

def inventory_rows(dataset,standard,references,locale,physical_name):
    t=TEXT.get(locale,TEXT["en"])
    rows=[]
    for _,(_,_,unit,f) in references.items():
        row=field_row(dataset,f)
        rows.append((name(row,locale),unit,stat(row,locale),f.code))
    for label,(column,unit) in sorted(standard.items(),
            key=lambda item:physical_key(Row(item[0],item[1][1],item[1][0],"",item[0]))):
        rows.append((physical_name(label),unit,t[5],column))
    return rows

def render_inventory(st,rows,*,note=False,aliases=False):
    """Metadata only; the series selectors are the sole editing authority."""
    t=labels(st.session_state)
    with st.expander(f"{t[0]} · {len(rows)}",expanded=False):
        if note:st.caption(t[7])
        if aliases:st.caption(t[8])
        st.dataframe(pd.DataFrame(rows,columns=t[1:5]),hide_index=True,
                     use_container_width=True,height=min(320,36+35*len(rows)))
