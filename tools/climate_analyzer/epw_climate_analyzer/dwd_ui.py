"""DWD candidate observation route. The common catalogue owns selection."""
from __future__ import annotations

import pandas as pd

from .climate_model import CANONICAL_VARIABLES
from .dwd import PRODUCTS, available_products, fetch_station_dataset
from .i18n import get_locale

_LABELS = {
    "en": ("Selected station","Available observations","From date (UTC)","Through date (UTC)",
           "Measured variables to load","Load measured climate data","No available observations","No variables selected","Invalid date interval"),
    "de": ("Ausgewählte Station","Verfügbare Beobachtungen","Von (UTC)","Bis (UTC)",
           "Messgrößen zum Laden","Gemessene Klimadaten laden","Keine Beobachtungen verfügbar","Keine Messgrößen ausgewählt","Ungültiger Zeitraum"),
    "es": ("Estación seleccionada","Observaciones disponibles","Desde (UTC)","Hasta (UTC)",
           "Variables medidas para cargar","Cargar datos climáticos medidos","No hay observaciones disponibles","Ninguna variable seleccionada","Intervalo no válido"),
    "ru": ("Выбранная станция","Доступные наблюдения","С (UTC)","По (UTC)",
           "Измеряемые величины","Загрузить измеренные климатические данные","Нет доступных наблюдений","Нет выбранных величин","Неверный период"),
}

def render_dwd_station_details(st, station, archives):
    labels = _LABELS.get(get_locale(st.session_state), _LABELS["en"])
    st.markdown("#### " + labels[0])
    st.caption(str(station["name"])+" · DEU · Deutscher Wetterdienst (DWD)")
    st.caption("ID: "+str(station["station_id"]))
    st.caption(f'{station["latitude"]:.5f}, {station["longitude"]:.5f} · {station["elevation_m"]:.0f} m')
    st.caption(labels[1]+" · 10 min · UTC · historical")
    coverage = available_products(archives,str(station["station_id"]))
    st.dataframe(pd.DataFrame([
        {"Dataset": product, "From": min(a.start for a in files).date().isoformat(),
         "To": max(a.end for a in files).date().isoformat()}
        for product,files in coverage.items()
    ]), hide_index=True)

def render_dwd_controls(st, station, archives, activate):
    labels = _LABELS.get(get_locale(st.session_state), _LABELS["en"])
    coverage = available_products(archives,str(station["station_id"]))
    if not coverage:
        st.warning(labels[6])
        return
    all_files = [a for files in coverage.values() for a in files]
    earliest = min(a.start for a in all_files).date()
    latest = max(a.end for a in all_files).date()
    default_start = max(earliest,(pd.Timestamp(latest)-pd.Timedelta(days=30)).date())
    key = "dwd_"+str(station["station_id"])
    c1,c2 = st.columns(2)
    start = c1.date_input(labels[2],default_start,min_value=earliest,max_value=latest,key=key+"_start")
    end = c2.date_input(labels[3],latest,min_value=earliest,max_value=latest,key=key+"_end")
    if end < start:
        st.error(labels[8])
        return
    st.markdown("#### "+labels[4])
    fields = [v[0] for product in coverage for v in PRODUCTS[product][2].values()]
    selected = st.multiselect(labels[4],fields,default=fields,
        format_func=lambda x: CANONICAL_VARIABLES[x].description+" ("+CANONICAL_VARIABLES[x].unit+")",
        key=key+"_variables")
    st.caption("DWD Climate Data Center · historical · 10 min · opendata.dwd.de")
    if not selected:
        st.warning(labels[7])
        return
    if st.button(labels[5],type="primary",key=key+"_load"):
        try:
            dataset = fetch_station_dataset(station,archives,pd.Timestamp(start,tz="UTC"),
                pd.Timestamp(end,tz="UTC")+pd.Timedelta(hours=23,minutes=50),selected)
            activate(dataset)
            st.rerun()
        except Exception as exc:
            st.error(str(exc))
