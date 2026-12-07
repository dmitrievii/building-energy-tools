"""Compact measured service diagnostics; no provider objects in session state."""
from .i18n import get_locale
import os

KEY="_r244c_catalogue_service"
SELECTED="_r244c_service_station"
TEXT={
 "en":("Measured climate catalogue","Provider / network","Stations","Catalogue age","Refresh running","Refresh incomplete","No catalogue has been opened in this session.","Full station year and EPW admission","Select a GeoSphere station in Measured Climate first.","Open station-year audit","The selected station has no admitted hourly collection.","Unavailable","Some catalogue sources are unavailable. See Service & Diagnostics."),
 "de":("Messklimakatalog","Anbieter / Netz","Stationen","Katalogalter","Aktualisierung läuft","Aktualisierung unvollständig","In dieser Sitzung wurde noch kein Katalog geöffnet.","Vollständiges Stationsjahr und EPW-Zulassung","Zuerst eine GeoSphere-Station im Messklima wählen.","Stationsjahresprüfung öffnen","Für die Station ist keine Stundenkollektion zugelassen.","Nicht verfügbar","Einige Katalogquellen sind nicht verfügbar. Siehe Service & Diagnostik."),
 "es":("Catálogo de clima medido","Proveedor / red","Estaciones","Antigüedad del catálogo","Actualización en curso","Actualización incompleta","No se ha abierto un catálogo en esta sesión.","Año completo de estación y admisión EPW","Primero seleccione una estación GeoSphere en clima medido.","Abrir auditoría del año","La estación no dispone de una colección horaria admitida.","No disponible","Algunas fuentes del catálogo no están disponibles. Consulte Servicio y diagnóstico."),
 "ru":("Каталог измеренного климата","Поставщик / сеть","Станции","Возраст каталога","Обновление выполняется","Обновление не завершено","В этой сессии каталог ещё не открывался.","Полный год станции и допуск EPW","Сначала выберите станцию GeoSphere в измеренном климате.","Открыть проверку полного года","Для выбранной станции нет доступного почасового набора.","Недоступно","Некоторые источники каталога недоступны. См. Service & Diagnostics."),
}
def labels(state):return TEXT.get(get_locale(state),TEXT["en"])

def remember(state,catalogues,receipt,errors):
    # Only compact receipts, never retain catalogue frames, adapters, metadata.
    state[KEY]={"counts":{str(k):len(f) for k,f in catalogues.items()},
        "age_seconds":receipt.get("age_seconds"),"recorded_at":__import__("time").time(),
        "source":receipt.get("source"),"refresh_running":bool(receipt.get("refresh_running")),
        "refresh_error":str(receipt.get("refresh_error") or ""),
        "errors":{str(k):str(v) for k,v in errors.items()},
        "snapshot_id":receipt.get("snapshot_id")}

def select_station(state,provider,station_id):
    selected=(str(provider),str(station_id))
    if state.get(SELECTED)!=selected:
        state.pop("_r244c_open_station_audit",None)
    state[SELECTED]=selected

def qualification_receipts():
    # Keep historical CI provider census receipts in instrumentation only.
    return any(os.environ.get(k)=="1" for k in ("IGE_R244C_BROWSER","IGE_R235HF1_BROWSER","IGE_R235A_BROWSER","IGE_R233C3_BROWSER","IGE_R236_BROWSER","IGE_R235Q_CLOUD_BROWSER"))

def render(st):
    state=st.session_state;l=labels(state)
    st.subheader(l[0])
    info=state.get(KEY)
    if info is None:st.caption(l[6])
    else:
        import pandas as pd
        from time import time
        st.dataframe(pd.DataFrame([{l[1]:k,l[2]:v} for k,v in info["counts"].items()]),
                     hide_index=True,use_container_width=True)
        age=info.get("age_seconds")
        if age is not None:
            st.caption(f"{l[3]}: {(age+max(0,time()-info['recorded_at']))/3600:.1f} h")
        # This is the last observed receipt; opening diagnostics does not
        # initiate a public catalogue refresh or acquire provider data.
        if info["refresh_running"]:st.caption(l[4])
        if info["refresh_error"]:st.warning(l[5]+": "+info["refresh_error"])
        for name,error in info["errors"].items():st.warning(name+": "+error)
    selected=state.get(SELECTED)
    if selected is None or selected[0]!="geosphere":
        st.subheader(l[7]);st.caption(l[8]);return
    if not st.checkbox(l[9],key="_r244c_open_station_audit",value=False):return
    from .measured_integration import AT_KEYS,at_metadata
    from .temporal_contract import Resolution
    from . import geosphere as geo
    from .station_year_ui import render_station_year
    key=next(k for k in AT_KEYS if k.resolution==Resolution.HOURLY)
    try:
        metadata=at_metadata(key)
        stations=[s for s in geo.parse_stations(metadata) if s.station_id==selected[1]]
        if len(stations)!=1:st.warning(l[10]);return
        render_station_year(st,stations[0],metadata)
    except Exception as exc:st.warning(str(exc))
