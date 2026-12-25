"""R2.37: reference-statistic admission for the shared EPW variable explorer.

A reference timestamp is not an interval certificate. This module owns only
the projection, descriptive admissibility and source provenance. The existing
explorer owns the controls and chart kernels; source frames are never mutated.
"""
from dataclasses import dataclass, replace, field as dataclass_field
from functools import cached_property
import os
import pandas as pd
import numpy as np
from . import measured_science as science
from .observed_plot_range import observed_plot_frame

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
    if field.statistic=="category":values=field.values.astype("string")
    else:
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

def categorical_figure(frame,field,view,labels):
    import plotly.graph_objects as go
    observed=frame[field.quantity].dropna().astype(str)
    if view=="Category frequency":
        counts=observed.value_counts().sort_index()
        fig=go.Figure(go.Bar(x=counts.index,y=counts.to_numpy()))
        fig.update_xaxes(type="category",title=labels[0]);fig.update_yaxes(title=labels[1])
    elif view=="Category time series":
        fig=go.Figure(go.Scatter(x=observed.index,y=observed,mode="markers",connectgaps=False))
        fig.update_yaxes(type="category",categoryorder="category ascending",title=labels[0])
    else:raise ValueError("Unknown categorical chart")
    return fig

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
    resolution:str="hourly"
    source_statistic:str="provider_reference_value"
    _matrix_loader:object=dataclass_field(default=None,repr=False,compare=False)
    @cached_property
    def resolved_heatmap(self):
        return (self.matrix,self.heatmap_reference) if self._matrix_loader is None else self._matrix_loader()
    def heatmap_dimensions(self):
        # The existing scientific hour gate remains authoritative. Calendar
        # comparison needs only valid native reference labels, not hours.
        if self.circular or self.source_statistic=="category" or self.resolution=="annual":return ()
        return (("Hour of day","Year") if self.resolved_heatmap[0] is not None else ("Year",))
    def heatmap_periods(self,comparison):
        if comparison not in self.heatmap_dimensions():raise ValueError("Unadmitted heatmap dimension")
        return ("Month",) if self.resolution=="monthly" else ("Day","Week","Month")
    def heatmap_statistics(self,column,period,comparison):
        from .aggregations import heatmap_statistic_options
        if comparison=="Hour of day" and period=="Day":
            return ("Mean",)
        if comparison=="Year" and ((self.resolution=="daily" and period=="Day") or self.resolution=="monthly"):
            return ("Mean",) # native cell identity, not a resampled mean
        # Published values support descriptive statistics. Totals are only
        # sums of explicitly extensive published source values, never hours
        # or a completeness claim. Hour cells already passed the exact gate.
        allowed=heatmap_statistic_options(column)
        stats=tuple(s for s in allowed if s!="Total" or self.source_statistic=="sum")
        return stats or ("Mean",)
    def heatmap_single(self,period,comparison):
        return (comparison=="Hour of day" and period=="Day") or (comparison=="Year" and
            ((self.resolution=="daily" and period=="Day") or self.resolution=="monthly"))
    def heatmap_matrix_for(self,frame,column,period,comparison,statistic):
        from .aggregations import temporal_heatmap_matrix
        from .temporal_filtering import with_time_basis,CHRONOLOGICAL
        if period not in self.heatmap_periods(comparison) or statistic not in self.heatmap_statistics(column,period,comparison):
            raise ValueError("Unadmitted reference heatmap configuration")
        if comparison=="Hour of day":
            matrix=self.resolved_heatmap[0]
            if period=="Day":return matrix
            # Reuse only occupied, previously qualified hour cells. No
            # inference of an hour from unqualified sub-hourly observations.
            occupied=matrix.T.stack()
            idx=pd.DatetimeIndex(pd.to_datetime(occupied.index.get_level_values(0),format="%Y-%m-%d",utc=True))+pd.to_timedelta(occupied.index.get_level_values(1),unit="h")
            data=pd.DataFrame({column:occupied.to_numpy()},index=idx)
            data=with_time_basis(data,CHRONOLOGICAL,copy=False)
            matrix=temporal_heatmap_matrix(data,column,period.lower(),comparison,statistic)
            return matrix.reindex(index=range(24))
        # Use the first/last observed reference label, not empty request edges.
        frame=observed_plot_frame(frame,column)
        if frame.empty:return pd.DataFrame()
        matrix=temporal_heatmap_matrix(frame,column,period.lower(),comparison,statistic)
        if matrix.empty:return matrix
        idx=pd.DatetimeIndex(frame.index)
        years=idx.isocalendar().year if period=="Week" else idx.year
        return matrix.reindex(index=range(int(min(years)),int(max(years))+1))
    def heatmap_note(self,locale,comparison,statistic):
        notes={
          "en":("Year comparison uses published reference labels (ISO week-year for weeks). Statistics describe available records, not complete periods.","Total is the sum of available published values, not a verified full-period total.","Hour comparison uses qualified hourly cells; no hourly reconstruction from calendar records."),
          "de":("Jahresvergleich nach veröffentlichten Bezugszeitpunkten (ISO-Wochenjahr bei Wochen). Statistik verfügbarer Werte, keine vollständigen Perioden.","Summe verfügbarer Originalwerte, keine bestätigte vollständige Periodensumme.","Stundenvergleich aus qualifizierten Stundenzellen; keine Stundenrekonstruktion aus Kalenderwerten."),
          "es":("Comparación anual por etiquetas publicadas (año ISO para semanas). Estadísticas de registros disponibles, no de períodos completos.","Suma de valores publicados disponibles, no un total completo verificado.","Comparación horaria de celdas calificadas; sin reconstrucción horaria de registros de calendario."),
          "ru":("Сравнение по опубликованным меткам (для недель — год ISO). Статистика доступных наблюдений, а не полных периодов.","Сумма доступных опубликованных значений, не подтверждённая сумма полного периода.","Сравнение по квалифицированным часовым ячейкам; без восстановления часов из календарных данных.")}
        n=notes.get(locale,notes["en"])
        return (n[0] if comparison=="Year" else n[2])+(" "+n[1] if statistic=="Total" else "")
    def description(self,locale):
        return TEXT.get(locale,TEXT["en"])[1]
    def record_label(self,locale):
        return TEXT.get(locale,TEXT["en"])[0]
    def interpretation(self,values,locale):
        from .i18n.formatting import format_number
        t=TEXT.get(locale,TEXT["en"])
        def n(value, decimals=2):return format_number(value,locale=locale,decimals=decimals,grouping=decimals==0 or locale!="en")
        if self.source_statistic=="category":
            return f"{t[3]}: {n(int(values.notna().sum()),0)}. {t[1]}"
        v=pd.to_numeric(values,errors="coerce").dropna()
        v=v[np.isfinite(v)]
        result=f"{t[3]}: {n(len(v),0)}. {t[1]}"
        if len(v) and not self.circular and self.source_statistic!="category":
            result+=f" {t[4]}: {n(float(v.min()))} {self.unit}; {t[5]}: {n(float(v.max()))} {self.unit}; {t[6]}: {n(float(v.mean()))} {self.unit}."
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

def chart_options(field):
    circular="direction" in field.quantity or field.statistic in ("direction","paired_max_direction")
    if field.statistic=="category":return ("Category time series","Category frequency")
    charts=["Time series / Profile"]
    if not circular:
        if field.resolution in ("10min","hourly","daily","monthly"):
            charts.append("Heat map")
        charts.extend(("Duration curve","Histogram"))
        if field.resolution in ("10min","hourly","daily"):
            charts.extend(("Monthly boxplot","Monthly violin plot"))
    return tuple(charts)

def admission(field,frame,*,lazy=False,dataset=None):
    circular="direction" in field.quantity or field.statistic in ("direction","paired_max_direction")
    fixed=field.resolution in ("10min","hourly")
    scalar=not circular and field.statistic!="category"
    state=field.quantity in SCALAR_STATE or field.quantity.startswith("ground_temperature_")
    descriptive=not field.native_only and fixed and scalar and state and field.statistic in SCALAR_STATS
    periods=("Native","Daily","Weekly","Monthly","Seasonal","Annual") if descriptive else ("Native",)
    if scalar and field.statistic in ("mean","provider_mean","min","max","sum"):
        if field.resolution=="monthly":periods=("Native","Annual")
        elif field.resolution=="daily":periods=("Native","Monthly","Annual")
    charts=chart_options(field)
    def load_matrix():
        if not scalar:return None,None
        matrix=mode=None
        try:
            frame_view=observed_plot_frame(frame,field.quantity)
            selected=replace(field,values=frame_view[field.quantity],
                bounds=None if field.bounds is None else field.bounds.loc[frame_view.index])
            native_matrix,mode=science.heatmap_matrix(selected)
            if not native_matrix.empty:matrix=canonical_heatmap_layout(native_matrix)
        except ValueError:
            matrix=mode=None
        return matrix,mode
    def load_cached_matrix():
        if dataset is None:return load_matrix()
        from hashlib import sha256
        from .scientific_cache import cached
        idx=pd.DatetimeIndex(frame.index)
        # Exact selected coordinate sequence, not merely first/last dates.
        # Month/hour exclusions and differing clock representations matter.
        key=(field.code,field.quantity,field.statistic,field.resolution,str(idx.dtype),
             str(idx.tz),sha256(np.ascontiguousarray(idx.asi8).view(np.uint8)).digest())
        def clone(result):
            matrix,mode=result
            return (None if matrix is None else matrix.copy(deep=True),mode)
        return cached(dataset,"reference_heatmap",key,load_matrix,clone)
    matrix,mode=(None,None) if lazy else load_matrix()
    return ReferencePolicy(tuple(charts),periods,matrix,mode,circular,field.unit,field.resolution,
        field.statistic,load_cached_matrix if lazy else None)

def domain_title(page,field):
    if page=="Solar and Radiation":return "Solar radiation"
    if page=="Sky and Daylight":return "Sky cover"
    if page=="Wind and Ventilation":return "Wind"
    if page=="Precipitation and Snow":
        return "Snow cover" if "snow_depth" in field.quantity else "Precipitation"
    if page=="Humidity and Psychrometrics":return "Humidity"
    return page

def render_domain(st,dataset,page,fields,filter_frame,explorer,variables,render_plot,*,analysis_mode=None,standard_frame=None,standard_extras=None):
    from .i18n import get_locale,tr
    from .canonical_explorer_controls import choice,qualification_receipts
    from .canonical_analysis_menu import DOMAINS,reference_groups,heading,select_analysis,standard_explorer_specs
    from .i18n.explorer import option_label
    from .measured_variable_table import Row,name,stat,field_row,localized_names
    from .measured_science_ui import labels
    from .p6_report import set_context
    locale=get_locale(st.session_state);t=TEXT.get(locale,TEXT["en"]);l=labels(st)
    from .analytical_coverage import field_group,render_depth_panel
    groups=reference_groups(page,fields)
    if not groups:st.info(l[14]);return
    state=st.session_state
    psych=None
    if analysis_mode is None:
        st.header(heading(page,locale))
        options=list(groups)
        if page=="Humidity and Psychrometrics":
            try:psych=science.psychrometric_mean_state(fields)
            except ValueError:pass
            if psych is not None:options.append("Psychrometric scatter relationships")
        analysis_mode=select_analysis(st,state,page,options,locale)
    if analysis_mode=="Psychrometric scatter relationships":
        if psych is None:
            try:psych=science.psychrometric_mean_state(fields)
            except ValueError:st.info(t[2]);return
        temp=next(f for f in fields.values() if f.quantity=="dry_bulb_temperature_c")
        filtered=filter_frame(project(temp))
        psych=psych.loc[psych.index.intersection(filtered.index)]
        if psych.empty:st.info(t[2]);return
        import plotly.graph_objects as go
        state["_active_filtered_export_df"]=psych.rename_axis("reference_label")
        fig=go.Figure(go.Scatter(x=psych.dry_bulb_temperature_c,y=psych.humidity_ratio_g_kg,mode="markers"))
        fig.update_layout(title=l[8],xaxis_title="°C",yaxis_title="g/kg dry air")
        render_plot(fig,t[17])
        return
    available=groups.get(analysis_mode,{})
    from .measured_parameter_order import physical_key
    available=dict(sorted(available.items(),key=lambda cf:physical_key(Row(cf[0],cf[1].unit,cf[1].quantity,cf[1].statistic,cf[1].native_title or cf[1].display_name or cf[1].evidence))))
    if not available:st.info(l[14]);return
    # Allocate receipts before the chart-dependent layout. A stable single
    # element replaces its prior content even if the number of controls changes.
    science_receipt=canonical_receipt=None
    if qualification_receipts():
        science_receipt=st.container(key="_r235b_science_receipt").empty()
        canonical_receipt=st.container(key="_r237_canonical_receipt").empty()
    def physical_name(f):
        row=field_row(dataset,f)
        translated=localized_names(row)
        if translated:return name(row,locale)
        for label,(quantity,unit) in variables.items():
            if (quantity,unit)==(f.quantity,f.unit):return option_label(label,locale)
        return name(row,locale)
    # Native IDs disambiguate provider quantities and statistics that share a
    # physical name. Never collapse mean, min, max or total-precipitation IDs.
    names={c:physical_name(f) for c,f in available.items()}
    if page=="Sky and Daylight":
        from .i18n.sky import label as sky_label
        for c,f in available.items():
            if f.quantity=="sunshine_duration_s":names[c]=sky_label("Measured sunshine duration",locale)
        quantity_label=sky_label("Quantity",locale)
    else:quantity_label=option_label("Variable",locale)
    if page=="Solar and Radiation":
        from .i18n.solar import label as solar_label
        choice(st,state,solar_label("Radiation basis",locale),["Source radiation"],
               key="solar_explorer_basis",format_func=lambda v:solar_label(v,locale))
    derived=standard_explorer_specs(analysis_mode,standard_frame,variables,available) if standard_frame is not None else {}
    extras=dict(standard_extras or {})
    entries=list(available)+[("__canonical__",v) for v in derived]+[("__special__",v) for v in extras]
    def shown(c):
        if isinstance(c,tuple):
            v=c[1]
            return extras[v][0] if c[0]=="__special__" else option_label(v,locale)
        n=names[c]
        return n if list(names.values()).count(n)==1 else f"{n} · {stat(available[c],locale)} ({c})"
    from . import loaded_variables as loaded,universal_overlay as overlay
    # The same inventory as Overlay; the existing domain selector remains
    # the only editing authority and keeps its stable canonical widget key.
    loaded.render_inventory(st,loaded.inventory_rows(dataset,derived,
        overlay.reference_specs(dataset,available,locale),locale,
        lambda v:option_label(v,locale)))
    code=choice(st,state,quantity_label,entries,key="r237_field_"+page,format_func=shown)
    if isinstance(code,tuple):
        label=code[1]
        if code[0]=="__special__":extras[label][1]();return
        prefix={"Temperature":"Temperature","Humidity and Psychrometrics":"Humidity",
                "Wind and Ventilation":"Wind","Solar and Radiation":"Solar radiation",
                "Sky and Daylight":"Sky cover","Precipitation and Snow":"Precipitation"}[page]
        if analysis_mode=="Snow depth explorer":prefix="Snow cover"
        state["_active_filtered_export_df"]=standard_frame
        return explorer(standard_frame,[label],label,prefix,fixed_variable_label=label,
                        variable_specs={label:derived[label]})
    field=available[code]
    prefix=domain_title(page,field)
    from .scientific_cache import frame as cached_frame
    projection=cached_frame(dataset,"reference_projection",(field.code,field.quantity,field.statistic,field.resolution),lambda:project(field))
    frame=filter_frame(projection)
    if frame.empty or not frame[field.quantity].notna().any():
        st.info(t[2]);return
    filtered_frame=frame
    # The canonical export retains selected source labels and missing records,
    # including empty request edges. The chart envelope is presentation-only.
    state["_active_filtered_export_df"]=filtered_frame[[field.quantity]].rename_axis("reference_label")
    frame=observed_plot_frame(frame,field.quantity,categorical=field.statistic=="category")
    if frame.empty:st.info(t[2]);return
    policy=admission(field,frame,lazy=True,dataset=dataset)
    # No generic hourly climate-summary or synthesis calculations are invoked
    # to build the report context for a reference-statistics figure.
    set_context(state,page=page,source=dataset.display_name,
        location=f"{dataset.location.city}, {dataset.location.country}",site=dataset.location,
        source_id=dataset.climate_id,extra={"source field":field.code,"physical quantity":field.quantity,
          "unit":field.unit,"source statistic":field.statistic,"reference resolution":field.resolution,
          "reference":field.reference,"evidence":field.evidence,"first timestamp":str(frame.index.min()),
          "last timestamp":str(frame.index.max()),"selected records":len(filtered_frame),"plotted records":len(frame),
          "time basis":frame.attrs.get("climate_time_basis","Chronological"),
          "statistics basis":"valid source records; no physical duration"})
    label=next((k for k,v in variables.items() if v==(field.quantity,field.unit)),physical_name(field))
    view=explorer(frame,[label],label,prefix,fixed_variable_label=label,
        reference_policy=policy,variable_specs={label:(field.quantity,field.unit)},
        reference_field=field)
    # Ground depth views are admitted only under the canonical ground mode.
    if analysis_mode=="Ground temperature":
        render_depth_panel(st,available,filtered_frame.index,render_plot,locale,"r242f_ground_"+dataset.climate_id)
    # Coverage, raw source descriptions and full original export belong to
    # Data Quality / the standard plot export. Receipts are test-only.
    if science_receipt is not None:
        aliases={"Time series / Profile":"series","Heat map":"heatmap","Duration curve":"frequency","Histogram":"histogram","Monthly boxplot":"boxplot","Monthly violin plot":"violin","Category time series":"category_series","Category frequency":"category_frequency"}
        science_receipt.caption(field.code+" | "+field.quantity+" | "+field.statistic+" | "+field.resolution+" | "+aliases.get(view,"unavailable"))
        canonical_receipt.caption(prefix+" | "+str(view)+" | "+field.resolution+" | record_statistics")
        # Browser checks use exactly the production canonical export popover.


def calendar_reference_aggregate(frame,column,period):
    """Aggregate complete calendar periods without reconstructing finer records."""
    resolution=frame.attrs.get("r237_reference_resolution")
    statistic=frame.attrs.get("r237_reference_statistic")
    if resolution not in ("daily","monthly") or period not in ("Monthly","Annual") or (resolution=="monthly" and period=="Monthly"):
        raise ValueError("Unsupported calendar aggregation")
    if statistic not in ("mean","provider_mean","min","max","sum"):
        raise ValueError("Unsupported source statistic")
    idx=pd.DatetimeIndex(frame.index)
    labels=idx.tz_localize(None) if idx.tz is not None else idx
    native=labels.to_period("M" if resolution=="monthly" else "D")
    if native.has_duplicates:raise ValueError("Duplicate native calendar periods")
    values=pd.Series(pd.to_numeric(frame[column],errors="coerce").to_numpy(),index=native)
    values=values.where(np.isfinite(values))
    groups=native.asfreq("Y" if period=="Annual" else "M")
    result={}
    for group in groups.unique().sort_values():
        expected=pd.period_range(group.start_time,group.end_time,freq=native.freq)
        v=values.reindex(expected)
        if v.isna().any():result[group.start_time]=np.nan
        elif statistic in ("mean","provider_mean"):
            weights=expected.days_in_month if resolution=="monthly" else np.ones(len(expected))
            result[group.start_time]=float(np.average(v,weights=weights))
        else:result[group.start_time]=float(getattr(v,statistic)())
    out=pd.Series(result,dtype=float,name=column)
    out.index=pd.DatetimeIndex(out.index)
    if idx.tz is not None:out.index=out.index.tz_localize(idx.tz)
    return out
