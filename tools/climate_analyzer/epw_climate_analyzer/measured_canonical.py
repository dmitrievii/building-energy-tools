"""R2.37: reference-statistic admission for the shared EPW variable explorer.

A reference timestamp is not an interval certificate. This module owns only
the projection, descriptive admissibility and source provenance. The existing
explorer owns the controls and chart kernels; source frames are never mutated.
"""
from dataclasses import dataclass, replace
import os
import pandas as pd
import numpy as np
from . import measured_science as science

LANGS=("en","de","es","ru")
TEXT={
 "en":("Number of observations","Statistics of valid published source records, not reconstructed hours or duration-weighted climate means.","No valid records remain in the selected range.","Valid observations","Minimum","Maximum","Arithmetic mean of records","Published statistic","Source reference","Variable","Temperature","Humidity","Solar radiation","Sky cover","Wind","Precipitation","Snow cover","Qualified psychrometric mean state"),
 "de":("Anzahl der Beobachtungen","Statistik gültiger veröffentlichter Quellwerte, keine rekonstruierten Stunden oder zeitgewichteten Klimamittel.","Keine gültigen Werte im gewählten Zeitraum.","Gültige Beobachtungen","Minimum","Maximum","Arithmetisches Mittel der Werte","Veröffentlichte Statistik","Quellbezug","Variable","Temperatur","Feuchte","Solarstrahlung","Bewölkung","Wind","Niederschlag","Schneedecke","Qualifizierter psychrometrischer Mittelzustand"),
 "es":("Número de observaciones","Estadística de registros publicados válidos, sin horas reconstruidas ni medias climáticas ponderadas por duración.","No quedan registros válidos en el intervalo seleccionado.","Observaciones válidas","Mínimo","Máximo","Media aritmética de registros","Estadística publicada","Referencia de origen","Variable","Temperatura","Humedad","Radiación solar","Nubosidad","Viento","Precipitación","Nieve","Estado psicrométrico medio cualificado"),
 "ru":("Количество наблюдений","Статистика действительных опубликованных значений, без восстановления часовых данных и взвешивания по длительности.","В выбранном диапазоне нет действительных значений.","Действительные наблюдения","Минимум","Максимум","Среднее арифметическое наблюдений","Опубликованная статистика","Временная привязка источника","Переменная","Температура","Влажность","Солнечное излучение","Облачность","Ветер","Осадки","Снежный покров","Допустимое среднее психрометрическое состояние"),
}
SCALAR_STATE={"dry_bulb_temperature_c","relative_humidity_pct","dew_point_temperature_c",
              "atmospheric_station_pressure_pa","vapour_pressure_pa","wind_speed_m_s","total_sky_cover_tenths"}
SCALAR_STATS={"mean","sample","provider_reference_value"}
def enabled():
    return os.environ.get("IGE_R237_CANONICAL")=="1"

def project(field):
    """One exact field, no invented rows, no source-interval metadata."""
    values=pd.to_numeric(field.values,errors="coerce").astype(float)
    values=values.where(np.isfinite(values))
    frame=values.rename(field.quantity).to_frame()
    frame.attrs={"r237_reference_resolution":field.resolution,
        "r237_reference_statistic":field.statistic,"r237_reference":field.reference}
    # The canonical filter consumes month_index/hour_of_day and the profile
    # renderer consumes the same calendar helpers. These are coordinates
    # derived from existing labels, never new observations or physical bounds.
    from .analysis_clock import add_calendar_columns
    return add_calendar_columns(frame)

def normalized_export(frame,field):
    """Export precisely the selected source quantity and its original labels."""
    return frame[[field.quantity]].to_csv(index_label="reference_label").encode("utf-8")

@dataclass(frozen=True)
class ReferencePolicy:
    charts:tuple[str,...]
    periods:tuple[str,...]
    matrix:pd.DataFrame|None
    heatmap_reference:str|None
    circular:bool
    unit:str
    def description(self,locale):
        return TEXT.get(locale,TEXT["en"])[1]
    def record_label(self,locale):
        return TEXT.get(locale,TEXT["en"])[0]
    def interpretation(self,values,locale):
        t=TEXT.get(locale,TEXT["en"])
        v=pd.to_numeric(values,errors="coerce").dropna()
        v=v[np.isfinite(v)]
        result=f"{t[3]}: {len(v):,}. {t[1]}"
        if len(v) and not self.circular:
            result+=f" {t[4]}: {v.min():.2f} {self.unit}; {t[5]}: {v.max():.2f} {self.unit}; {t[6]}: {v.mean():.2f} {self.unit}."
        return result

def canonical_heatmap_layout(native_matrix):
    """Adapt only display geometry, never change measured values.

    Missing calendar dates are all-NaN display columns, not inserted
    source records. Dates are x, 0..23 are y, as in the EPW explorer.
    """
    dates=pd.DatetimeIndex(pd.to_datetime(native_matrix.index,format="%Y-%m-%d"))
    if dates.empty or dates.hasnans or dates.has_duplicates:
        raise ValueError("Invalid measured calendar grid")
    if not dates.is_monotonic_increasing:
        raise ValueError("Unordered measured calendar grid")
    expected=pd.date_range(dates[0],dates[-1],freq="D").strftime("%Y-%m-%d")
    matrix=native_matrix.T.reindex(index=range(24),columns=expected)
    matrix.index.name="hour"
    matrix.columns.name="date"
    return matrix

def admission(field,frame):
    circular="direction" in field.quantity or field.statistic in ("direction","paired_max_direction")
    fixed=field.resolution in ("10min","hourly")
    scalar=not circular
    state=field.quantity in SCALAR_STATE or field.quantity.startswith("ground_temperature_")
    descriptive=fixed and scalar and state and field.statistic in SCALAR_STATS
    periods=("Native","Daily","Weekly","Monthly","Seasonal","Annual") if descriptive else ("Native",)
    charts=["Time series / Profile"]
    matrix=mode=None
    if scalar:
        try:
            # Preserve the already-qualified provider reference/physical-window
            # distinction. The canonical heatmap kernel consumes this matrix.
            selected=replace(field,values=frame[field.quantity],
                bounds=None if field.bounds is None else field.bounds.loc[frame.index])
            native_matrix,mode=science.heatmap_matrix(selected)
            if not native_matrix.empty:
                # Provider operator: date rows × hour columns. Canonical
                # renderer: hour rows × date columns. Do not mix the axes.
                matrix=canonical_heatmap_layout(native_matrix)
                charts.append("Heat map")
        except ValueError:
            matrix=mode=None
        charts.extend(("Duration curve","Histogram"))
        if field.resolution in ("10min","hourly","daily"):
            charts.extend(("Monthly boxplot","Monthly violin plot"))
    return ReferencePolicy(tuple(charts),periods,matrix,mode,circular,field.unit)

def domain_title(page,field):
    if page=="Solar and Radiation":return "Solar radiation"
    if page=="Sky and Daylight":return "Sky cover"
    if page=="Wind and Ventilation":return "Wind"
    if page=="Precipitation and Snow":
        return "Snow cover" if "snow_depth" in field.quantity else "Precipitation"
    if page=="Humidity and Psychrometrics":return "Humidity"
    return page

def render_domain(st,dataset,page,fields,filter_frame,explorer,variables,render_plot):
    from .i18n import get_locale,tr
    from .i18n.widgets import localized_selectbox
    from .i18n.explorer import option_label
    from .measured_variable_table import Row,name,stat
    from .measured_science_ui import labels
    from .p6_report import set_context
    locale=get_locale(st.session_state);t=TEXT.get(locale,TEXT["en"]);l=labels(st)
    available={c:f for c,f in fields.items() if science.GROUPS.get(f.quantity)==page and f.values.notna().any()}
    if not available:st.info(l[14]);return
    state=st.session_state
    def physical_name(f):
        for label,(quantity,unit) in variables.items():
            if (quantity,unit)==(f.quantity,f.unit):return option_label(label,locale)
        return name(Row(f.code,f.unit,f.quantity,f.statistic,f.quantity.replace("_"," ")),locale)
    # Native IDs disambiguate provider quantities and statistics that share a
    # physical name. Never collapse mean, min, max or total-precipitation IDs.
    code=localized_selectbox(st,state,t[9],list(available),key="r237_field_"+page,
        format_func=lambda c:f"{physical_name(available[c])} [{available[c].unit}] · {stat(available[c],locale)} · {available[c].code}")
    field=available[code]
    prefix=domain_title(page,field)
    st.caption(f"{t[7]}: {stat(field,locale)} · {field.resolution}")
    st.caption(f"{t[8]}: {field.reference} · {field.evidence}")
    frame=filter_frame(project(field))
    if frame.empty or not frame[field.quantity].notna().any():
        st.info(t[2]);return
    policy=admission(field,frame)
    st.caption(policy.description(locale))
    # No generic hourly climate-summary or synthesis calculations are invoked
    # to build the report context for a reference-statistics figure.
    set_context(state,page=page,source=dataset.display_name,
        location=f"{dataset.location.city}, {dataset.location.country}",site=dataset.location,
        source_id=dataset.climate_id,extra={"source field":field.code,"physical quantity":field.quantity,
          "unit":field.unit,"source statistic":field.statistic,"reference resolution":field.resolution,
          "reference":field.reference,"evidence":field.evidence,"first timestamp":str(frame.index.min()),
          "last timestamp":str(frame.index.max()),"selected records":len(frame),
          "time basis":frame.attrs.get("climate_time_basis","Chronological"),
          "statistics basis":"valid source records; no physical duration"})
    label=next((k for k,v in variables.items() if v==(field.quantity,field.unit)),physical_name(field))
    view=explorer(frame,[label],label,prefix,fixed_variable_label=label,
        reference_policy=policy,variable_specs={label:(field.quantity,field.unit)})
    if view=="Heat map" and policy.heatmap_reference:st.caption(policy.heatmap_reference)
    # Preserve the pre-existing strictly admitted psychrometric operator,
    # independent of the descriptive chart selection.
    if page=="Humidity and Psychrometrics":
        try:psych=science.psychrometric_mean_state(fields)
        except ValueError:psych=None
        if psych is not None:
            with st.expander(t[17],expanded=False):
                import plotly.graph_objects as go
                fig=go.Figure(go.Scatter(x=psych.dry_bulb_temperature_c,y=psych.humidity_ratio_g_kg,mode="markers"))
                fig.update_layout(title=l[8],xaxis_title="°C",yaxis_title="g/kg dry air")
                render_plot(fig,l[8])
    n=int(frame[field.quantity].notna().sum())
    st.caption(f"{l[6]}: {n} · {l[7]}: {len(frame)-n}")
    aliases={"Time series / Profile":"series","Heat map":"heatmap","Duration curve":"frequency","Histogram":"histogram","Monthly boxplot":"boxplot","Monthly violin plot":"violin"}
    with st.container(key="_r235b_science_receipt"):
        st.caption(field.code+" | "+field.quantity+" | "+field.statistic+" | "+field.resolution+" | "+aliases.get(view,"unavailable"))
    with st.container(key="_r237_canonical_receipt"):
        st.caption(prefix+" | "+str(view)+" | "+field.resolution+" | record_statistics")
    st.download_button(l[9],normalized_export(frame,field),
       file_name="normalized_"+field.code.replace(":","_")+".csv",mime="text/csv",key="r235b_csv_"+dataset.climate_id+"_"+page)
