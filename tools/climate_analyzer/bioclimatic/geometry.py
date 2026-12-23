"""R2.51B CEC geometry kernel; reference arithmetic, independent of UI.
Pressure is explicit and instance-local. No legacy Givoni modifications.
"""
from dataclasses import dataclass
import math
import struct

def f(x):
    return struct.unpack('f',struct.pack('f',x))[0]
def F(t): return f(f(f(t*9)/5)+32)
def C(t): return f(f(f(t-32)*5)/9)

@dataclass(frozen=True)
class Parameters:
    low: float=20.
    high: float=24.
    rh: float=80.
    dew: float=-3.
    wet: float=19.
    mass: float=25/3
    flush: float=50/3
    evap_eff: float=.5
    vent_rh: float=90.
    vent_wet: float=205/9
    natural_extension: float=20/9
    fan_extension: float=20/9
    balance: float=115/9
    wind_delta: float=100/9
    shade_radiation: float=315.4574
    mass_reduction: float=5/3
    solar_low: float=157.7287
    solar_high: float=315.4574
    solar_increment: float=50/9
    solar_low_lag: int=3
    solar_high_lag: int=12
    wind_min: float=8.49376
    station_height: float=33*.3048
    building_height: float=33*.3048
    wind_cap: float=1.524
    wind_base: float=.2032
    wind_gain: float=5/9/.3052883

def geometry(p=Parameters(), pressure_pa=101325.):
    if not math.isfinite(pressure_pa) or pressure_pa<=0:
        raise ValueError('invalid pressure')
    P=f(pressure_pa/6894.757293168)
    l,u,b,dp=map(f,(p.low,p.high,p.wet,p.dew))
    if not dp<l<u or not 0<p.rh<=100 or not dp<b<u:
        raise ValueError('invalid comfort parameters')
    def ps(t):
        r=f(t+f(459.67))
        a=[-10214.16462,-4.89350301,-.00537657944,1.92023769e-7,3.55758316e-10,-9.03446883e-14,4.1635019] if t<32 else [-10440.39708,-11.2946496,-.027022355,1.289036e-5,-2.478068e-9,0,6.5459673]
        return math.exp(a[0]/r+a[1]+sum(a[i+2]*r**(i+1) for i in range(4))+a[6]*math.log(r))
    def wf(t,rh=100):
        v=ps(t)*f(rh/100)
        if v>=P: raise ValueError('vapour pressure exceeds total pressure')
        return .62198*v/(P-v)
    def w(t,rh=100): return f(wf(F(t),rh))
    def wb_ratio(t,b): return ((1093-.556*b)*wf(b)-.24*f(t-b))/(1093+.444*t-b)
    def wet(t,x):
        b=t;n=1
        while n<50:
            d=x-wb_ratio(t,b)
            if d<-.00005:b=f(b-f(1/n))
            elif d>.00005:n+=1;b=f(b+f(1/(n-1)))
            else:return b
        raise ValueError('wet bulb failed')
    def intersection(rh,b,start):
        t=start
        for _ in range(50):
            d=f(wet(t,wf(t,rh))-b)
            if abs(d)<1e-5:return C(t)
            t=f(t-d)
        raise ValueError('intersection failed')
    # CC CEC effective wet-bulb boundary (designZone.calcWRatio3).
    q0=intersection(p.rh,F(b),u)
    if q0<l-.1 or q0>u+.1:
        edge=l if q0<l-.1 else u
        b=C(wet(F(edge),wf(F(edge),p.rh)))
    q=intersection(p.rh,F(b),F(l));lo=w(dp);a=w(l,p.rh);mid=w(q,p.rh);hi=f(wb_ratio(F(u),F(b)));sl=w(l);su=w(u)
    # The reference wet-bulb iteration has finite resolution; retain its
    # computed intersection rather than rejecting boundary coincidences.
    lo=min(lo,a,hi)
    out={1:[(l,lo),(l,a)]+[(t,w(t,p.rh)) for t in range(math.ceil(l)+1,math.floor(q))]+[(q,mid),(u,hi),(u,lo)],2:[(l,0),(l,sl),(l,f(.03)),(140,f(.03)),(140,0)]}
    for z,d in [(3,f(p.mass)),(4,f(p.flush))]:out[z]=[(q,mid),(f(q+d),mid),(f(u+d),hi),(f(u+d),lo),(u,lo),(u,hi)]
    for z,ext in [(5,60),(6,f(60+f((60-u)*p.evap_eff)))]:out[z]=[(l,lo),(u,lo),(u,hi),(q,mid),(ext,f(wb_ratio(140,F(b)))),(60,f(wb_ratio(140,wet(F(l),lo))))]
    tb=f(p.balance)
    out[9]=[(tb,w(tb))]+[(t,w(t)) for t in range(math.ceil(tb)+1,math.floor(l))]+[(l,sl),(l,0),(tb,0)] if tb<l else []
    cold=f(l-f(p.wind_delta));hot=f(u+f(p.wind_delta));out[12]=[(cold,w(cold)),(-40,w(cold)),(-40,0),(cold,0)];out[120]=[(hot,f(.032)),(60,f(.032)),(60,0),(hot,0)]
    out[13]=[(l,lo),(u,lo),(u,0),(l,0)];out[14]=[(l,a),(l,sl)]+[(t,w(t)) for t in range(math.ceil(l)+1,math.floor(u))]+[(u,su),(u,hi),(q,mid)]+[(t,w(t,p.rh)) for t in range(math.floor(q),math.ceil(l),-1)]
    out[15]=[(u,0),(u,su),(u,f(.03)),(140,f(.03)),(140,0)];out[16]=[(l,0),(l,sl),(-40,f(.03)),(-40,0)]
    rh_lim=max(p.rh,p.vent_rh);wb_lim=max(p.vent_wet,b,C(wet(F(l),wf(F(l),rh_lim))))
    v=intersection(rh_lim,F(f(wb_lim)),F(l));rh=f((P*lo/(.62198+lo))*100/ps(F(u)))
    for z,d in [(7,p.natural_extension),(8,p.fan_extension)]:
        right=C(F(f(u+f(d))))
        out[z]=[(l,a),(l,w(l,rh_lim))]+[(t,w(t,rh_lim)) for t in range(math.ceil(l)+1,math.floor(v))]+[(v,w(v,rh_lim)),(right,f(wb_ratio(F(f(u+f(d))),F(f(wb_lim))))),(right,w(right,rh)),(u,lo),(u,hi),(q,mid)]+[(t,w(t,p.rh)) for t in range(math.floor(q),math.ceil(l),-1)]
    return out

def contains(vertices,x,y):
    crossings=0
    for (x0,y0),(x1,y1) in zip(vertices,vertices[1:]+vertices[:1]):
        if y<y0 and y<y1 or y>=y0 and y>=y1 or x>=x0 and x>=x1:continue
        if x<x0 and x<x1:crossings+=1 if y0<y1 else -1;continue
        if x<x0+(y-y0)*(x1-x0)/(y1-y0):crossings+=1 if y0<y1 else -1
    return crossings!=0
