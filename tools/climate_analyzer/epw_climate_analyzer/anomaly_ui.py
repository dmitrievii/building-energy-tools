"""Historical anomaly controls; target filter and reference archive are distinct."""
from __future__ import annotations
from .climate_anomalies import available, QUANTITIES, VIEWS, figure, MIN_REFERENCE_YEARS

def panel(st,target,reference,render):
    from .i18n import get_locale,tr
    from .i18n.extended_surface import message,shown,known_error,anomaly_quantity,anomaly_table
    from .i18n.widgets import localized_selectbox,localized_radio
    state=st.session_state;locale=get_locale(state)
    def m(key,**values):return message(state,key,**values)
    st.header(tr("nav.anomalies",locale=locale))
    options=available(reference)
    if not options:
        st.info(m("anomaly_load"))
        return
    years=sorted(set(reference.index.year))
    if len(years)<MIN_REFERENCE_YEARS:
        st.info(m("anomaly_short"))
        return
    st.caption(m("anomaly_scope"))
    c=localized_selectbox(st,state,m("climate_quantity"),options,format_func=lambda k:anomaly_quantity(k,locale),key="r221_anomaly_quantity")
    default=(1991,2020) if years[0]<=1991 and years[-1]>=2020 else (years[0],years[-1])
    start,end=st.slider(m("reference_years"),min_value=int(years[0]),max_value=int(years[-1]),value=default,key=f"r221_anomaly_reference_{years[0]}_{years[-1]}")
    if end-start+1<MIN_REFERENCE_YEARS:
        st.info(m("minimum_reference"))
        return
    view=localized_selectbox(st,state,tr("explorer.chart_type",locale=locale),VIEWS,key="r221_anomaly_view",format_func=lambda v:shown(state,v))
    targets=sorted(set(target.index.year))
    if not targets:
        st.info(m("no_target_years"))
        return
    year=st.selectbox(m("target_year"),targets,index=len(targets)-1,key="r221_anomaly_year") if view in VIEWS[:2] else None
    relative=False
    if QUANTITIES[c].total and view!=VIEWS[1]:
        relative=localized_radio(st,state,m("anomaly_representation"),["Absolute difference","Relative difference [%]"],horizontal=True,key="r221_anomaly_relative",format_func=lambda v:shown(state,v)).startswith("Relative")
    try:
        f,note,a=figure(target,reference,c,start,end,view,year=year,relative=relative,locale=locale)
    except ValueError as exc:
        st.info(known_error(state,exc));return
    render(f,note)
    with st.expander(m("reference_coverage"),expanded=False):
        st.caption(m("reference_counts"))
        st.dataframe(anomaly_table(state,a["reference"]),use_container_width=True)
        st.caption(m("annual_reference_count",count=str(a["annual_n"])))
        st.dataframe(a["coverage"],use_container_width=True)
        st.download_button(m("download_anomalies"),a["anomalies"].to_csv().encode("utf-8"),file_name=f"{c}_anomalies_reference_{start}_{end}.csv",mime="text/csv",key="r221_anomaly_csv")
