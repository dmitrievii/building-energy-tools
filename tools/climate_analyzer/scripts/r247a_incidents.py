"""Qualification-only durable acquisition diagnostics. No provider retry or
scientific behavior changes; do not retain decoded payloads or source frames."""
from contextlib import contextmanager, ExitStack
from functools import wraps
from pathlib import Path
from time import perf_counter
from unittest.mock import patch
from collections import Counter
import json
import os

def atomic_json(path,data):
    path=Path(path)
    temp=path.with_name(path.name+".tmp")
    with temp.open("w",encoding="utf-8") as f:
        json.dump(data,f,indent=2,default=str,allow_nan=False)
        f.flush()
        os.fsync(f.fileno())
    os.replace(temp,path)

def exception_chain(exc):
    result=[];seen=set()
    while exc is not None and id(exc) not in seen and len(result)<12:
        seen.add(id(exc))
        response=getattr(exc,"response",None)
        status=getattr(response,"status_code",None)
        result.append({"type":type(exc).__name__,"module":type(exc).__module__,
            "message":str(exc)[:1500],"http_status":status})
        exc=exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)
    return result

class AcquisitionJournal:
    def __init__(self,path):
        self.path=Path(path);self.start=perf_counter();self.counts=Counter()
        self.last=None
    def event(self,name,**details):
        from scripts.r244b_performance_qualification import reading
        self.counts[name]+=1
        self.last={"event":name,"elapsed_seconds":perf_counter()-self.start,
                   "memory":reading(),**details}
        # Flush each event to the host-mounted evidence directory; no retained
        # growing in-memory event list. The event journal survives SIGKILL.
        with self.path.open("a",encoding="utf-8") as f:
            f.write(json.dumps(self.last,default=str,allow_nan=False)+"\n")
            f.flush()
    def summary(self):
        return {"counts":dict(self.counts),"last":self.last}
    def timed(self,original,name,describe=None):
        @wraps(original)
        def wrapper(*args,**kwargs):
            detail=describe(args,kwargs) if describe else {}
            self.event(name+".start",**detail)
            start=perf_counter()
            try:
                value=original(*args,**kwargs)
            except BaseException as exc:
                self.event(name+".error",seconds=perf_counter()-start,
                           exception_chain=exception_chain(exc),**detail)
                raise
            self.event(name+".complete",seconds=perf_counter()-start,**detail)
            return value
        return wrapper
    @contextmanager
    def capture(self,provider):
        from epw_climate_analyzer import measured_progress
        journal=self
        class Target:
            def event(self,event,completed=None,total=None,unit=None):
                journal.event("progress."+event,completed=completed,total=total,unit=unit)
        with ExitStack() as stack:
            stack.enter_context(patch.object(measured_progress._LOCAL,"target",Target(),create=True))
            if provider=="geosphere":
                from epw_climate_analyzer import geosphere as geo
                def query(args,kwargs):
                    q=kwargs.get("params") or {}
                    return {"start":q.get("start"),"end":q.get("end"),
                            "parameters":q.get("parameters"),"station_ids":q.get("station_ids")}
                stack.enter_context(patch.object(geo,"_bounded_get_json",self.timed(
                    geo._bounded_get_json,"geosphere.request_decode",query)))
            elif provider=="meteoswiss":
                from epw_climate_analyzer import meteoswiss_networks as networks
                from epw_climate_analyzer import meteoswiss_ui as ui
                stack.enter_context(patch.object(networks,"load_network_asset",self.timed(
                    networks.load_network_asset,"swiss.archive",lambda a,k:{"asset":a[1].name})))
                stack.enter_context(patch.object(networks,"merge_network_frames",self.timed(
                    networks.merge_network_frames,"swiss.archive_merge")))
                stack.enter_context(patch.object(ui,"normalize_field",self.timed(
                    ui.normalize_field,"swiss.normalize",lambda a,k:{"code":a[2]})))
                stack.enter_context(patch.object(ui,"capability",self.timed(
                    ui.capability,"swiss.capability",lambda a,k:{"analysis":a[0]})))
            self.event("acquisition.start",provider=provider)
            try:yield
            except BaseException as exc:
                self.event("acquisition.error",exception_chain=exception_chain(exc))
                raise
            else:self.event("acquisition.complete")
