"""Request-level observation admission and coverage, independent of QC.

Count source reference labels, never infer equivalent measurement durations.
Do not construct a dense time index, interpolate, or rewrite observed values.
Only requested physical/native fields participate; QC cannot admit a request.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

ATTR="r238_observation_coverage"
RES={"t":"10min","h":"hourly","d":"daily","m":"monthly","y":"annual"}
FIXED={"10min":10,"hourly":60,"daily":1440}

def expected_labels(resolution,start,stop,*,calendar="utc_reference"):
    """Half-open reference-label envelope. Integer arithmetic, not dense dates."""
    resolution=RES.get(resolution,resolution)
    start,stop=pd.Timestamp(start),pd.Timestamp(stop)
    if start.tz is None or stop.tz is None or stop<=start:
        raise ValueError("Invalid observation coverage request envelope")
    start,stop=start.tz_convert("UTC"),stop.tz_convert("UTC")
    if resolution in FIXED:
        step=pd.Timedelta(minutes=FIXED[resolution])
        first=start.ceil(f"{FIXED[resolution]}min")
        return max(0,int((stop-first+step-pd.Timedelta(nanoseconds=1))//step))
    if resolution not in ("monthly","annual"):
        raise ValueError("Unknown observation reference cadence")
    annual=resolution=="annual"
    if annual and calendar=="hydrological_year":
        # Published label placement is not yet established. Full calendar
        # reference years may be counted, partial dates are not extrapolated.
        if (start.month,start.day,start.hour,start.minute,start.second)!=(1,1,0,0,0) or (stop.month,stop.day,stop.hour,stop.minute,stop.second)!=(1,1,0,0,0):
            return None
        return stop.year-start.year
    def before(t):
        pos=t.year if annual else t.year*12+t.month-1
        boundary=t.normalize().replace(day=1,month=1) if annual else t.normalize().replace(day=1)
        return pos+int(t>boundary)
    return before(stop)-before(start)

def attach(frame,fields,resolution,start,stop,*,absent_columns=(),allow_native_text=False,calendar="utc_reference",native_token_columns=()):
    """Attach immutable-sized, per-field counts to the original source frame.

    'native_only' means a returned nonnumeric native observation, not an
    admitted scientific numerical input. Presence is not quality approval.
    A completely empty request is rejected without replacing the active data.
    """
    fields=tuple(fields)
    if not fields or len({c for c,_ in fields})!=len(fields):
        raise ValueError("Invalid observation coverage field selection")
    if not isinstance(frame.index,pd.DatetimeIndex) or frame.index.tz is None or frame.index.has_duplicates or frame.index.hasnans:
        raise ValueError("Invalid observation coverage reference labels")
    if frame.columns.has_duplicates or not all(c in frame for _,c in fields):
        raise ValueError("Missing or ambiguous bound observation column")
    start,stop=pd.Timestamp(start),pd.Timestamp(stop)
    expected=expected_labels(resolution,start,stop,calendar=calendar)
    if ((frame.index<start)|(frame.index>=stop)).any():
        raise ValueError("Observation labels outside requested interval")
    rows=[]
    for code,col in fields:
        source=frame[col]
        numeric=pd.to_numeric(source,errors="coerce")
        if col in native_token_columns:
            finite=np.zeros(len(source),dtype=bool)
            native=source.notna().to_numpy(dtype=bool)
        else:
            finite=np.isfinite(numeric.to_numpy(dtype=float,na_value=np.nan))
            native=(source.notna() & numeric.isna()).to_numpy(dtype=bool) if allow_native_text else np.zeros(len(source),dtype=bool)
        if col in native_token_columns:
            finite=np.zeros(len(source),dtype=bool)
            native=source.notna().to_numpy(dtype=bool)
        present=finite|native
        count=int(finite.sum());text_count=int(native.sum());total=count+text_count
        denominator=expected if expected is not None and expected>=total else None
        if not total:status="not_returned" if col in absent_columns else "no_data"
        elif not count:status="native_only"
        elif denominator is None:status="available"
        elif count<denominator:status="partial"
        else:status="complete"
        labels=frame.index[present]
        rows.append(dict(code=code,column=col,status=status,numeric=count,native_text=text_count,
            expected=denominator,missing=None if denominator is None else denominator-total,
            numeric_pct=None if not denominator else 100.*count/denominator,
            first=None if not total else labels.min().isoformat(),
            last=None if not total else labels.max().isoformat()))
    loaded=sum(r["numeric"]+r["native_text"]>0 for r in rows)
    if not loaded:
        raise ValueError("No observations for any requested variable in selected interval: "+", ".join(r["code"] for r in rows))
    frame.attrs[ATTR]=dict(version=1,resolution=RES.get(resolution,resolution),
        start=start.isoformat(),stop_exclusive=stop.isoformat(),calendar=calendar,
        requested=len(rows),loaded=loaded,fields=tuple(rows))
    return frame.attrs[ATTR]

TEXT={
"en":("Requested observation coverage","Loaded variables","No observations","Not returned in archive","Partial","Complete","Available","Native nonnumeric only","Variable","Status","Numeric records","Native nonnumeric","Expected labels","Missing labels","Numeric coverage [%]","First observation","Last observation","Coverage counts published reference labels in the entire requested period; not physical duration or quality approval. Missing values are not filled."),
"de":("Messwertabdeckung des angeforderten Zeitraums","Geladene Messgrößen","Keine Messwerte","Nicht im Archiv enthalten","Teilweise","Vollständig","Verfügbar","Nur nichtnumerische Originalwerte","Messgröße","Status","Numerische Werte","Nichtnumerische Originalwerte","Erwartete Bezugszeitpunkte","Fehlende Bezugszeitpunkte","Numerische Abdeckung [%]","Erster Messwert","Letzter Messwert","Abdeckung der veröffentlichten Bezugszeitpunkte im gesamten angeforderten Zeitraum; keine physikalische Dauer oder Qualitätsfreigabe. Fehlwerte werden nicht ergänzt."),
"es":("Cobertura de observaciones solicitadas","Variables cargadas","Sin observaciones","No devuelta en el archivo","Parcial","Completa","Disponible","Solo valores originales no numéricos","Variable","Estado","Registros numéricos","Originales no numéricos","Etiquetas esperadas","Etiquetas ausentes","Cobertura numérica [%]","Primera observación","Última observación","Cobertura de etiquetas publicadas en todo el intervalo solicitado; no es duración física ni aprobación de calidad. No se rellenan valores ausentes."),
"ru":("Покрытие наблюдений за запрошенный период","Загружено величин","Нет наблюдений","Столбец отсутствует в архиве","Частично","Полностью","Доступно","Только нечисловые исходные значения","Величина","Статус","Числовые записи","Нечисловые исходные","Ожидаемые метки","Отсутствующие метки","Числовое покрытие [%]","Первое наблюдение","Последнее наблюдение","Покрытие опубликованных опорных меток за весь запрошенный период; не физическая длительность и не подтверждение качества. Пропуски не заполняются.")
}
def render(st,attrs,*,table=False):
    receipt=attrs.get(ATTR)
    if not receipt:return
    from .i18n import get_locale
    l=TEXT[get_locale(st.session_state)]
    statuses=dict(zip(("no_data","not_returned","partial","complete","available","native_only"),l[2:8]))
    missing=[r["code"] for r in receipt["fields"] if r["status"] in ("no_data","not_returned")]
    title=f'{l[1]}: {receipt["loaded"]} / {receipt["requested"]}'
    if missing:
        st.warning(title+" · "+l[2]+": "+", ".join(missing))
    elif table:st.caption(title)
    if table:
        st.subheader(l[0])
        st.caption(receipt["start"]+" → "+receipt["stop_exclusive"]+" (exclusive)")
        st.caption(l[17])
        rows=[{l[8]:r["code"],l[9]:statuses[r["status"]],l[10]:r["numeric"],
               l[11]:r["native_text"],l[12]:r["expected"],l[13]:r["missing"],
               l[14]:None if r["numeric_pct"] is None else round(r["numeric_pct"],2),
               l[15]:r["first"],l[16]:r["last"]} for r in receipt["fields"]]
        st.dataframe(pd.DataFrame(rows),hide_index=True,use_container_width=True)
