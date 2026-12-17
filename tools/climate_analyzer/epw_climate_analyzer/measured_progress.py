"""Session-thread scoped measured download progress.

Counts completed source batches/archives only. No fabricated time/byte estimate,
no shared callback on a cached provider adapter, and no completion claim before
successful activation. Existing explicit provider callbacks remain independent.
"""
from contextlib import contextmanager
from threading import local
from time import monotonic
import os
import logging
from .i18n import get_locale

_LOCAL=local()
LOG=logging.getLogger(__name__)
RECEIPT="_r244c_download_receipt"
TEXT={
 "en":("Preparing request","Downloading source data","Retrying source request","Splitting source request","Checking and assembling observations","Activating climate","Climate loaded","Load failed","batches","archives"),
 "de":("Anfrage wird vorbereitet","Quelldaten werden geladen","Quellanfrage wird wiederholt","Quellanfrage wird aufgeteilt","Messwerte werden geprüft und zusammengeführt","Klima wird aktiviert","Klima geladen","Laden fehlgeschlagen","Pakete","Archive"),
 "es":("Preparando solicitud","Descargando datos de origen","Reintentando solicitud","Dividiendo solicitud","Comprobando y reuniendo observaciones","Activando clima","Clima cargado","Error de carga","lotes","archivos"),
 "ru":("Подготовка запроса","Загрузка исходных данных","Повтор запроса","Разделение запроса","Проверка и объединение наблюдений","Активация климата","Климат загружен","Ошибка загрузки","пакетов","архивов"),
}
PROVIDERS={"geosphere":"GeoSphere Austria","dwd":"DWD","meteoswiss":"MeteoSwiss"}
def qualification():
    return any(os.environ.get(k)=="1" for k in ("IGE_R244C_BROWSER","IGE_R235HF1_BROWSER","IGE_R235A_BROWSER","IGE_R235Q_CLOUD_BROWSER"))

class Progress:
    def __init__(self,st,label,provider):
        self.st=st;self.provider=provider
        self.labels=TEXT.get(get_locale(st.session_state),TEXT["en"])
        self.status=st.status(PROVIDERS.get(provider,provider)+" · "+self.labels[0],expanded=True)
        self.slot=self.status.empty()
        self.completed=0;self.total=None;self.unit=None;self.phase="prepare"
        self.events=0;self.retries=0;self.splits=0
        self.last_fraction=None
        self.started=monotonic()
    def event(self,event,completed=None,total=None,unit=None):
        stage={"prepare":0,"batch_start":1,"batch_complete":1,"retry":2,"split":3,
               "load_complete":4,"validate":4,"activate":5,"success":6,"error":7}[event]
        from .website_performance_probe import count
        count("download."+self.provider+"."+event)
        self.events+=1
        self.phase=event
        if event=="retry":self.retries+=1
        if event=="split":self.splits+=1
        if total is not None:
            completed=int(completed);total=int(total)
            if total<=0 or not 0<=completed<=total:
                raise ValueError("Invalid source progress count")
            if self.total is not None and (total!=self.total or completed<self.completed):
                raise ValueError("Source progress must be monotonic")
            self.completed=completed;self.total=total;self.unit=unit
        prefix=PROVIDERS.get(self.provider,self.provider)+" · "
        label=prefix+self.labels[stage]
        if event in ("success","error"):
            self.slot.empty()
            self.status.update(label=label,state="complete" if event=="success" else "error",
                               expanded=event=="error")
        elif self.total is not None and event in ("batch_start","batch_complete","retry","split"):
            units=self.labels[9 if self.unit=="archives" else 8]
            fraction=self.completed/self.total
            if fraction!=self.last_fraction:
                self.slot.progress(fraction,text=f"{self.completed} / {self.total} {units}")
                self.last_fraction=fraction
            self.status.update(label=label,state="running",expanded=True)
        else:
            self.slot.empty()
            self.status.update(label=label,state="running",expanded=True)
    def receipt(self):
        return dict(provider=self.provider,phase=self.phase,completed=self.completed,total=self.total,
                    unit=self.unit,events=self.events,retries=self.retries,splits=self.splits,
                    elapsed_seconds=monotonic()-self.started)

def emit(event,completed=None,total=None,unit=None):
    target=getattr(_LOCAL,"target",None)
    if target is None:return
    try:target.event(event,completed,total,unit)
    except Exception:
        # A presentation error must not alter provider data or transport.
        LOG.exception("Measured progress presentation error")

def geo_event(event,completed,total):
    emit(event,completed,total,"batches")

def archive_counter(total):
    """Advance exactly once after each admitted archive has been parsed."""
    done=0
    if total>0:emit("batch_start",0,total,"archives")
    def advance():
        nonlocal done
        done+=1
        emit("batch_complete",done,total,"archives")
        emit("load_complete" if done==total else "batch_start",done,total,"archives")
    return advance

@contextmanager
def display(st,label,provider):
    # Existing lightweight provider-test doubles may have only spinner.
    if not hasattr(st,"status"):
        with st.spinner(label):yield
        return
    previous=getattr(_LOCAL,"target",None)
    target=Progress(st,label,provider)
    _LOCAL.target=target
    st.session_state.pop(RECEIPT,None)
    st.session_state.pop("_r248_activation_receipt",None)
    try:
        yield
    except BaseException:
        emit("error")
        raise
    else:emit("success")
    finally:
        _LOCAL.target=previous
        if qualification():st.session_state[RECEIPT]=target.receipt()

def render_receipt(st):
    if not qualification():return
    receipt=st.session_state.get(RECEIPT)
    if receipt is not None:
        import json
        with st.container(key="_r244c_download_receipt"):
            st.text(json.dumps(receipt,sort_keys=True))
        activation=st.session_state.get("_r248_activation_receipt")
        if receipt.get("phase")=="success" and activation is not None:
            with st.container(key="_r248_activation_receipt"):
                st.text(json.dumps(activation,sort_keys=True,default=str))
