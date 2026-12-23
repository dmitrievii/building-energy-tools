"""Canonical hourly classification and coordinate-independent field views."""
from dataclasses import dataclass
import math
from .applicability import evaluate
from .geometry import Parameters
from .probability_fields import aggregate_field

@dataclass(frozen=True)
class ClassifiedClimate:
    hours: tuple
    flags: tuple
    selected: tuple
    interval_hours: float = 1.

    @classmethod
    def build(cls,hours,p=Parameters(),pressure_pa=101325.,cyclic=False,selected=range(1,17),interval_hours=1.):
        hours=tuple(hours)
        selected=tuple(sorted(set(selected)))
        return cls(hours,tuple(evaluate(hours,p,pressure_pa,cyclic,selected,interval_hours)),selected,interval_hours)

    def points(self,strategy,coordinate="td",mode="independent",mask=None):
        if strategy not in self.selected:raise ValueError("strategy not classified")
        if coordinate not in ("td","id"):raise ValueError("unknown coordinate")
        if mode not in ("independent","residual"):raise ValueError("unknown mode")
        mask=tuple(mask) if mask is not None else (True,)*len(self.hours)
        if len(mask)!=len(self.hours):raise ValueError("mask alignment mismatch")
        result=[]
        for i,(h,f,keep) in enumerate(zip(self.hours,self.flags,mask)):
            if not keep:continue
            t,w=h.temperature,h.humidity_ratio
            if not math.isfinite(w) or w<0 or not math.isfinite(t):t=w=math.nan
            x=t if coordinate=="td" else 1.006*t+w*(2501+1.86*t)
            result.append((i,x,1000*w,f[mode=="residual"][strategy]))
        return result

    def field(self,strategy,x_edges,y_edges,coordinate="td",mode="independent",mask=None):
        points=self.points(strategy,coordinate,mode,mask)
        return aggregate_field([p[1] for p in points],[p[2] for p in points],
            [p[3] for p in points],[self.interval_hours]*len(points),x_edges,y_edges)

def field_matrix(cells,nx,ny,metric="probability"):
    """Unobserved cells are masked. No interpolation or invented support."""
    if metric not in ("probability","applicable","rejected","indeterminate","evaluated"):
        raise ValueError("unknown metric")
    return [[getattr(cells[i,j],metric) if (i,j) in cells else None
             for i in range(nx)] for j in range(ny)]
