"""Independent hourly applicability and selected-strategy residual dispatch."""
from dataclasses import dataclass
import math
from bisect import bisect_left
from .geometry import Parameters, geometry, contains

@dataclass(frozen=True)
class Hour:
    def __post_init__(self):
        # Canonical scalar boundary: pandas/NumPy operands must not leak
        # array-library boolean scalars into the tri-state dispatcher.
        for name in ('temperature','humidity_ratio','ghi','dni','wind'):
            object.__setattr__(self,name,float(getattr(self,name)))

    temperature: float
    humidity_ratio: float
    ghi: float = math.nan
    dni: float = math.nan
    wind: float = math.nan

def valid(x): return math.isfinite(x) and x>=0
def any_known(values):
    return True if True in values else None if None in values else False
def residual(value, alternatives):
    a=any_known(alternatives)
    if value is False or a is True:return False
    if value is None or a is None:return None
    return True

def evaluate(hours, p=Parameters(), pressure_pa=101325., cyclic=False, selected=range(1,17), interval_hours=1.):
    """Input must be a complete regular hourly chronology; gaps represented by NaN.
    Cyclic history is opt-in for complete typical years. None means indeterminate.
    Returns independent and residual flags, not a building energy prediction.
    """
    hours=tuple(hours);selected=set(selected)
    if not selected<=set(range(1,17)):raise ValueError('unknown strategy')
    if not math.isfinite(interval_hours) or interval_hours<=0:raise ValueError('invalid interval duration')
    def steps(duration):
        n=duration/interval_hours
        if not math.isclose(n,round(n),rel_tol=0,abs_tol=1e-9):raise ValueError('temporal boundary not aligned with interval grid')
        return round(n)
    history_steps=steps(24)
    if cyclic and len(hours)!=steps(8760):raise ValueError('cyclic history requires complete typical year')
    if p.station_height<=0 or p.building_height<=0 or p.wind_base<=0 or p.wind_cap<=0 or min(p.solar_low,p.solar_high)<=0:raise ValueError('invalid strategy parameters')
    if min(p.solar_low_lag,p.solar_high_lag)<0:raise ValueError('negative lag')
    polygons=geometry(p,pressure_pa)
    def state(h):return math.isfinite(h.temperature) and valid(h.humidity_ratio)
    def g(z,h):return contains(polygons[z],h.temperature,h.humidity_ratio) if state(h) else None
    comfort=[g(1,h) for h in hours]
    def index(i):return i%len(hours) if cyclic else i if 0<=i<len(hours) else None
    # Prefix counts and next beneficial index preserve the reference's
    # first-beneficial rule while avoiding a scan of every history window.
    n=len(hours)
    offset=history_steps if cyclic else 0
    indices=[j%n for j in range(-offset,n)] if n else []
    good=[]; bad=[]; missing=[]
    for k in indices:
        c=comfort[k]; t=hours[k].temperature
        good.append(c is not None and (t<p.low or c) and t<=p.high-p.mass_reduction)
        bad.append(c is False and not good[-1])
        missing.append(c is None)
    def prefix(values):
        out=[0]
        for v in values:out.append(out[-1]+int(v))
        return out
    pg,pb,pm=map(prefix,(good,bad,missing))
    starts=[j for j,v in enumerate(good) if v]
    def history(i,z):
        end=i+offset; start=end-history_steps
        if start<0 or pm[end]!=pm[start]:return None
        k=bisect_left(starts,start)
        if k==len(starts) or starts[k]>=end:return False
        b=pg[end]-pg[start]
        u=pb[end]-pb[starts[k]]
        return b*(1 if z==3 else 2)>u
    def solar(i,h,z):
        if not math.isfinite(h.temperature):return None
        if h.temperature>=p.low:return False
        lag,ref=(p.solar_low_lag,p.solar_low) if z==10 else (p.solar_high_lag,p.solar_high)
        k=index(i-steps(lag))
        if k is None or not valid(hours[k].dni):return None
        rad=hours[k].dni
        return rad>=ref and h.temperature+int(rad/ref)*p.solar_increment>=p.low
    result=[]
    for i,h in enumerate(hours):
        a={}
        for z in sorted(selected):
            if z in (10,11):v=solar(i,h,z);a[z]=None if v is None else bool(v);continue
            v=g(z,h)
            if z==12:v=any_known([v,g(120,h)])
            if v is not True:a[z]=v;continue
            if z==2:v=h.ghi>=p.shade_radiation if valid(h.ghi) else None
            elif z in (3,4):v=history(i,z)
            elif z==7:
                if not valid(h.wind):v=None
                else:
                    speed=min(p.wind_cap,h.wind*(274.32/p.station_height)**.14*(p.building_height/365.76)**.22)
                    delta=p.wind_gain*math.log(speed/p.wind_base) if speed>0 else 0
                    v=h.temperature-delta<=p.high
            elif z==8:v=p.fan_extension>0
            elif z==12:v=h.wind>=p.wind_min if valid(h.wind) else None
            a[z]=None if v is None else bool(v)
        d=dict(a)
        if 15 in d:d[15]=residual(d[15],[a[z] for z in (1,3,4,5,6,7,8,13,14) if z in a])
        if 16 in d:d[16]=residual(d[16],[a[z] for z in (9,10,11) if z in a])
        result.append((a,d,any_known([v for z,v in d.items() if z not in (2,12)])))
    return result
