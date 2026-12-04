"""DWD candidate observation route. The common catalogue owns selection."""
from __future__ import annotations

import pandas as pd

from .climate_model import CANONICAL_VARIABLES
from .dwd import products_for, available_products, available_resolutions, fetch_station_dataset
from .i18n.widgets import localized_selectbox, localized_multiselect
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

_RESOLUTION_LABELS = {
    "en": ("Temporal resolution","10-minute observations","Hourly observations"),
    "de": ("Zeitliche Auflösung","10-Minuten-Messwerte","Stündliche Messwerte"),
    "es": ("Resolución temporal","Observaciones de 10 minutos","Observaciones horarias"),
    "ru": ("Временное разрешение","10-минутные измерения","Часовые измерения"),
}

def render_dwd_station_details(st, station, archives):
    labels = _LABELS.get(get_locale(st.session_state), _LABELS["en"])
    st.markdown("#### " + labels[0])
    st.caption(str(station["name"])+" · DEU · Deutscher Wetterdienst (DWD)")
    st.caption("ID: "+str(station["station_id"]))
    st.caption(f'{station["latitude"]:.5f}, {station["longitude"]:.5f} · {station["elevation_m"]:.0f} m')
    st.caption(labels[1]+" · UTC · historical")
    station_id=str(station["station_id"])
    resolutions=available_resolutions(archives,station_id)
    st.dataframe(pd.DataFrame([
        {"Resolution [min]": minutes, "Dataset": product, "From": min(a.start for a in files).date().isoformat(),
         "To": max(a.end for a in files).date().isoformat()}
        for minutes in resolutions for product,files in available_products(archives,station_id,minutes).items()
    ]), hide_index=True)

def render_dwd_controls(st, station, archives, activate):
    labels = _LABELS.get(get_locale(st.session_state), _LABELS["en"])
    station_id=str(station["station_id"])
    resolutions=available_resolutions(archives,station_id)
    if not resolutions:
        st.warning(labels[6])
        return
    res_labels=_RESOLUTION_LABELS.get(get_locale(st.session_state),_RESOLUTION_LABELS["en"])
    res_map={10:res_labels[1],60:res_labels[2]}
    minutes=localized_selectbox(st,st.session_state,res_labels[0],resolutions,
        key="dwd_"+station_id+"_resolution",index=resolutions.index(60) if 60 in resolutions else 0,
        format_func=res_map.get)
    coverage = available_products(archives,station_id,minutes)
    if not coverage:
        st.warning(labels[6])
        return
    all_files = [a for files in coverage.values() for a in files]
    earliest = min(a.start for a in all_files).date()
    latest = max(a.end for a in all_files).date()
    default_start = max(earliest,(pd.Timestamp(latest)-pd.Timedelta(days=30)).date())
    key = "dwd_"+station_id+"_"+str(minutes)
    c1,c2 = st.columns(2)
    start = c1.date_input(labels[2],default_start,min_value=earliest,max_value=latest,key=key+"_start")
    end = c2.date_input(labels[3],latest,min_value=earliest,max_value=latest,key=key+"_end")
    if end < start:
        st.error(labels[8])
        return
    st.markdown("#### "+labels[4])
    fields = list(dict.fromkeys(v[0] for product in coverage for v in products_for(minutes)[product][2].values()))
    selected = localized_multiselect(st,st.session_state,labels[4],fields,default=fields,
        format_func=lambda x: CANONICAL_VARIABLES[x].description+" ("+CANONICAL_VARIABLES[x].unit+")",
        key=key+"_variables")
    st.caption(f"DWD Climate Data Center · historical · {minutes} min · opendata.dwd.de")
    if minutes==60:
        clock_notes={
            "en":"Archive coverage is not verified observation coverage. Historical UTC admission depends on station and variable metadata. Unresolved old clock periods are excluded; Solar records use approximate nearest-hour reference labels; raw timestamps and offsets are retained. These are not exact UTC-hour integrals.",
            "de":"Archivzeitraum ist nicht gleich bestätigte Messwertabdeckung. Historische UTC-Zulassung hängt von Stations- und Parametermetadaten ab. Ungeklärte alte Zeitbezüge werden ausgeschlossen; Solarwerte erhalten näherungsweise die nächstgelegene Stundenmarke; Originalzeit und Abweichung bleiben erhalten. Keine exakten UTC-Stundensummen.",
            "es":"La cobertura del archivo no garantiza observaciones. La admisión UTC histórica depende de los metadatos de estación y variable. Se excluyen periodos antiguos sin resolver; Las referencias solares se aproximan a la hora más cercana, conservando las marcas originales y desfases; no son integrales horarias UTC exactas.",
            "ru":"Период архива не гарантирует наличие измерений. Допуск исторических данных UTC зависит от метаданных станции и переменной. Неоднозначные старые периоды исключаются; Солнечные метки приближённо привязываются к ближайшему часу; исходное время и смещение сохраняются. Это не точные интегралы UTC-часов.",
        }
        st.caption(clock_notes.get(get_locale(st.session_state),clock_notes["en"]))
    if not selected:
        st.warning(labels[7])
        return
    if st.button(labels[5],type="primary",key=key+"_load"):
        try:
            dataset = fetch_station_dataset(station,archives,pd.Timestamp(start,tz="UTC"),
                pd.Timestamp(end,tz="UTC")+pd.Timedelta(days=1,minutes=-minutes),selected,minutes=minutes)
            activate(dataset)
            st.rerun()
        except Exception as exc:
            st.error(str(exc))

_TOTAL_LABELS = {
    "en": ("Total precipitation (water equivalent)", "Recorded precipitation duration", "Reported timestamps; instrument-dependent delay is not corrected. Partial periods are observed totals, not complete estimates.", "Daily", "Monthly", "Annual", "Valid records"),
    "de": ("Gesamtniederschlag (Wasseräquivalent)", "Gemessene Niederschlagsdauer", "Gemeldete Zeitstempel; geräteabhängige Verzögerung nicht korrigiert. Unvollständige Perioden enthalten nur beobachtete Summen.", "Täglich", "Monatlich", "Jährlich", "Gültige Messwerte"),
    "es": ("Precipitación total (equivalente de agua)", "Duración de precipitación registrada", "Marcas temporales originales; no se corrige el retraso instrumental. Los periodos incompletos contienen solo sumas observadas.", "Diario", "Mensual", "Anual", "Registros válidos"),
    "ru": ("Суммарные осадки (водный эквивалент)", "Измеренная продолжительность осадков", "Исходные временные метки; задержка прибора не корректируется. Неполные периоды содержат только наблюдаемые суммы.", "Суточные", "Месячные", "Годовые", "Действительные измерения"),
}

def total_precipitation_table(frame, column, period):
    if column not in ("total_precipitation_depth_mm","precipitation_duration_min"):
        raise ValueError("Unsupported DWD precipitation variable")
    rule={"daily":"D","monthly":"MS","annual":"YS"}[period]
    values=pd.to_numeric(frame[column],errors="coerce")
    grouped=values.resample(rule)
    return pd.DataFrame({"observed_sum":grouped.sum(min_count=1),"valid_records":grouped.count()})

def render_total_precipitation(st, frame):
    labels=_TOTAL_LABELS.get(get_locale(st.session_state),_TOTAL_LABELS["en"])
    options={"total_precipitation_depth_mm":labels[0]+" [mm]"}
    if "precipitation_duration_min" in frame and frame["precipitation_duration_min"].notna().any():
        options["precipitation_duration_min"]=labels[1]+" [min]"
    # Keep state canonical through the locale-independent option IDs.
    col=st.selectbox(labels[0],list(options),format_func=options.get,key="dwd_total_precip_column")
    period=st.selectbox("Period",["daily","monthly","annual"],index=1,
        format_func=dict(zip(("daily","monthly","annual"),labels[3:6])).get,key="dwd_total_precip_period")
    st.caption(labels[2])
    table=total_precipitation_table(frame,col,period).rename(columns={"observed_sum":options[col],"valid_records":labels[6]})
    st.bar_chart(table[[options[col]]])
    st.dataframe(table,use_container_width=True)


_SOLAR_REFERENCE_LABELS={
    "en":("Solar reference-time analysis","ST observations use approximate nearest-hour labels, not exact UTC-hour integrals. Directional shading and coupled solar physics are not admitted. Totals contain only observed values.","Reference-hour observations","Monthly observed sum","Annual observed sum","Valid records","Global irradiation","Diffuse irradiation","Downward longwave irradiation"),
    "de":("Solarstrahlung nach Bezugszeit","ST-Messungen nutzen näherungsweise Stundenmarken, keine exakten UTC-Stundensummen. Richtungsabhängige Verschattung und gekoppelte Solarphysik sind nicht freigegeben. Summen enthalten nur Messwerte.","Stundenbezugswerte","Monatliche beobachtete Summe","Jährliche beobachtete Summe","Gültige Messwerte","Globalstrahlung","Diffusstrahlung","Atmosphärische Gegenstrahlung"),
    "es":("Análisis por referencia solar","Las observaciones ST usan referencias horarias aproximadas, no integrales UTC exactas. No se admiten sombras direccionales ni física solar acoplada. Las sumas contienen solo observaciones.","Observaciones de referencia horaria","Suma mensual observada","Suma anual observada","Registros válidos","Irradiación global","Irradiación difusa","Irradiación de onda larga descendente"),
    "ru":("Анализ радиации по опорному времени","Измерения ST привязаны к приближённым часовым меткам, а не к точным интегралам UTC-часов. Направленное затенение и связанный солнечный расчёт не допускаются. Суммы содержат только наблюдаемые значения.","Часовые наблюдения по опорному времени","Наблюдаемая месячная сумма","Наблюдаемая годовая сумма","Действительные измерения","Глобальная радиация","Диффузная радиация","Нисходящая длинноволновая радиация"),
}

def render_solar_reference_notice(st):
    labels=_SOLAR_REFERENCE_LABELS.get(get_locale(st.session_state),_SOLAR_REFERENCE_LABELS["en"])
    st.warning(labels[1])

def render_solar_reference_analysis(st,frame):
    labels=_SOLAR_REFERENCE_LABELS.get(get_locale(st.session_state),_SOLAR_REFERENCE_LABELS["en"])
    st.header(labels[0])
    names=dict(zip(("global_horizontal_radiation_wh_m2","diffuse_horizontal_radiation_wh_m2","horizontal_infrared_radiation_intensity_wh_m2"),labels[6:9]))
    options=[c for c in names if c in frame and frame[c].notna().any()]
    if not options:
        st.info(_LABELS.get(get_locale(st.session_state),_LABELS["en"])[6])
        return
    col=localized_selectbox(st,st.session_state,labels[0],options,key="dwd_solar_ref_variable",format_func=names.get)
    modes={"native":labels[2],"monthly":labels[3],"annual":labels[4]}
    mode=localized_selectbox(st,st.session_state,labels[0],list(modes),key="dwd_solar_ref_mode",format_func=modes.get)
    values=pd.to_numeric(frame[col],errors="coerce")
    if mode=="native":
        table=values.to_frame(names[col]+" [Wh/m²]")
        st.line_chart(table)
    else:
        grouped=values.resample("MS" if mode=="monthly" else "YS")
        table=pd.DataFrame({names[col]+" [Wh/m²]":grouped.sum(min_count=1),labels[5]:grouped.count()})
        st.bar_chart(table[[names[col]+" [Wh/m²]"]])
    st.dataframe(table,use_container_width=True)
