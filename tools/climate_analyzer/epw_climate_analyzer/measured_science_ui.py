"""R2.35B native-period physical explorer using existing chart kernels."""
import pandas as pd
import numpy as np
from . import measured_science as science
from .i18n import get_locale
from .i18n.widgets import localized_selectbox
from .charts import profile_line_chart,temporal_heatmap_chart
from .extended_visualization import probability_figure

TEXT={
"en":("Physical quantity","Chart type","Native time series","Empirical frequency","Day-hour heat map","Published source statistic; no inferred hourly reconstruction or cross-provider window equivalence.","Valid records","Missing or rejected records","Derived psychrometric mean-state (measured pressure only)","Normalized value","Reference labels","Native statistic","Probability is the fraction of valid records, not physical duration.","Circular direction is not a scalar frequency distribution.","No qualified physical diagram for this selection.","Scientific field admission"),
"de":("Physikalische Größe","Diagrammtyp","Native Zeitreihe","Empirische Häufigkeit","Tag-Stunde-Heatmap","Veröffentlichte Originalstatistik; keine Stundenrekonstruktion oder unterstellte Gleichheit der Messfenster.","Gültige Werte","Fehlende oder verworfene Werte","Abgeleiteter psychrometrischer Mittelzustand (nur Messdruck)","Normierter Wert","Bezugszeitpunkte","Originalstatistik","Wahrscheinlichkeit ist der Anteil gültiger Werte, nicht die physikalische Dauer.","Windrichtung ist keine skalare Häufigkeitsverteilung.","Kein qualifiziertes physikalisches Diagramm für diese Auswahl.","Wissenschaftliche Parameterfreigabe"),
"es":("Magnitud física","Tipo de gráfico","Serie temporal nativa","Frecuencia empírica","Mapa de calor día-hora","Estadística publicada; sin reconstrucción horaria ni equivalencia supuesta de intervalos.","Registros válidos","Registros ausentes o rechazados","Estado psicrométrico medio derivado (solo presión medida)","Valor normalizado","Etiquetas de referencia","Estadística nativa","La probabilidad es la fracción de registros válidos, no la duración física.","La dirección circular no es una distribución escalar.","No hay gráfico físico cualificado.","Admisión científica de variables"),
"ru":("Физическая величина","Тип диаграммы","Исходный временной ряд","Эмпирическая частота","Тепловая карта день-час","Исходная статистика; без восстановления часовых данных и предположения об одинаковых интервалах.","Действительные значения","Отсутствующие или отклонённые значения","Расчётное психрометрическое среднее состояние (только измеренное давление)","Нормированное значение","Опорные временные метки","Исходная статистика","Вероятность — доля действительных значений, не физическая длительность.","Направление ветра не является скалярным распределением.","Нет квалифицированной физической диаграммы.","Научный допуск параметров")}
def labels(st):return TEXT.get(get_locale(st.session_state),TEXT["en"])

def render_domain(st,dataset,page,fields):
    import plotly.graph_objects as go
    l=labels(st);state=st.session_state
    from .i18n import get_locale
    from .measured_variable_table import field_name,stat
    locale=get_locale(state)
    from .analytical_coverage import field_group
    available={c:f for c,f in fields.items() if field_group(f)==page and f.values.notna().any()}
    if not available:st.info(l[14]);return
    st.caption(l[5])
    code=localized_selectbox(st,state,l[0],list(available),key="r235b_"+dataset.climate_id+"_"+page,
        format_func=lambda c:f"{field_name(dataset,available[c],locale)} [{available[c].unit}] · {stat(available[c],locale)} · {available[c].code}")
    field=available[code]
    st.caption(f"{field.reference} · {field.evidence}")
    st.caption(l[11]+": "+field.statistic+" · "+field.resolution)
    from .observed_plot_range import observed_plot_frame
    frame=observed_plot_frame(field.values.rename(field.quantity).to_frame(),field.quantity,
                              categorical=field.statistic=="category")
    frame.attrs["canonical_native_interval_minutes"]=dataset.temporal.native_interval_minutes
    options=["series"]
    if "direction" not in field.quantity and field.statistic not in ("direction","paired_max_direction","category"):options.append("frequency")
    try:
        from dataclasses import replace
        selected=replace(field,values=frame[field.quantity],
                         bounds=None if field.bounds is None else field.bounds.loc[frame.index])
        matrix,mode=science.heatmap_matrix(selected)
        options.append("heatmap")
    except ValueError:
        matrix=None
    if page=="Humidity and Psychrometrics":
        try:
            psych=science.psychrometric_mean_state(fields)
            options.append("psych")
        except ValueError:psych=None
    names=dict(zip(("series","frequency","heatmap","psych"),(l[2],l[3],l[4],l[8])))
    view=localized_selectbox(st,state,l[1],options,key="r235b_chart_"+dataset.climate_id+"_"+code,format_func=names.get)
    title=field_name(dataset,field,locale)+" · "+stat(field,locale)
    if view=="series":
        # The existing Native profile path does not resample or aggregate.
        if field.statistic=="category":
            fig=go.Figure(go.Scatter(x=frame.index,y=frame[field.quantity],mode="markers",connectgaps=False))
            fig.update_yaxes(type="category")
        else:fig=profile_line_chart(frame,field.quantity,"Native",title,field.unit)
        fig.update_xaxes(title_text=l[10])
    elif view=="frequency":
        # Reuse the canonical empirical probability kernel, never its physical-hours output.
        fig=probability_figure(frame,field.quantity,field.unit)
        fig.update_layout(title=l[3],xaxis_title="%")
        st.caption(l[12])
    elif view=="heatmap":
        fig=temporal_heatmap_chart(frame,field.quantity,"day","Hour of day","Mean",title,field.unit,matrix_override=matrix)
        st.caption(mode)
    else:
        # Existing psychrometric engine; no fictitious pressure or hourly mean of
        # nonlinear derived properties. Plot only the derived states at coincident labels.
        fig=go.Figure(go.Scatter(x=psych.dry_bulb_temperature_c,y=psych.humidity_ratio_g_kg,mode="markers"))
        fig.update_layout(title=l[8],xaxis_title="°C",yaxis_title="g/kg dry air")
        st.caption(l[8])
    st.plotly_chart(fig,use_container_width=True,key="r235b_plot_"+dataset.climate_id+"_"+page)
    n=int(field.values.notna().sum())
    st.caption(f"{l[6]}: {n} · {l[7]}: {len(field.values)-n}")
    with st.container(key="_r235b_science_receipt"):
        st.caption(field.code+" | "+field.quantity+" | "+field.statistic+" | "+field.resolution+" | "+view)
    st.download_button(l[9],field.values.rename(field.quantity).to_csv(index_label="reference_label").encode("utf-8"),
       file_name="normalized_"+field.code.replace(":","_")+".csv",mime="text/csv",key="r235b_csv_"+dataset.climate_id+"_"+page)

def render_report(st,fields,refused):
    st.subheader(labels(st)[15])
    st.dataframe(science.report(fields,refused),hide_index=True,use_container_width=True)
