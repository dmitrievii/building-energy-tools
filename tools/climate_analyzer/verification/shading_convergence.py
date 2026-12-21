"""Independent midpoint reference and closed-form shading verification."""
import numpy as np
import pandas as pd
from epw_climate_analyzer.solar_shading import shaded_fraction

GEOM=dict(facade=180.,width=2.3,height=1.1,overhang=.47,left_fin=.36,right_fin=.82)
AZIMUTHS=[91.,110.,145.,180.,215.,250.,269.]
ELEVATIONS=[5.,25.,55.,80.]
GRIDS=[50,100,200,500,700,1000,2000]

def ray_reference(az,el,n,g):
    x=(np.arange(n)[None,:]+.5)*g['width']/n
    z=(np.arange(n)[:,None]+.5)*g['height']/n
    rel,beta=np.deg2rad(az-g['facade']),np.deg2rad(el)
    a,b,c=np.cos(beta)*np.sin(rel),np.cos(beta)*np.cos(rel),np.sin(beta)
    top=(g['height']-z)/c
    tx,ty=x+a*top,b*top
    hit=(tx>=0)&(tx<=g['width'])&(ty>=0)&(ty<=g['overhang'])
    if abs(a)>1e-12:
        edge=g['width'] if a>0 else 0.
        fin=g['right_fin'] if a>0 else g['left_fin']
        ts=(edge-x)/a
        hit |= (ts>=0)&(b*ts<=fin)&(z+c*ts<=g['height'])
    return float(hit.mean())

def main():
    rows=[]
    for n in GRIDS:
        e=np.array([ray_reference(a,b,n,GEOM)-float(shaded_fraction(a,b,**GEOM)) for a in AZIMUTHS for b in ELEVATIONS])
        rows.append(dict(grid=f'{n}x{n}',points=n*n,n_cases=len(e),max_abs_err=np.abs(e).max(),rmse=np.sqrt((e**2).mean()),mean_bias=e.mean()))
    df=pd.DataFrame(rows)
    print(df.to_string(index=False,float_format=lambda v:f'{v:.3e}'))
    df.to_csv('shading_convergence.csv',index=False)
    g=dict(facade=180.,width=2.,height=1.5,overhang=.6,left_fin=0.,right_fin=0.)
    rows=[]
    for el in [10.,20.,30.,45.,60.,68.2,70.,80.]:
        closed=min(1.,g['overhang']*np.tan(np.deg2rad(el))/g['height'])
        impl=float(shaded_fraction(180.,el,**g))
        rows.append(dict(elevation=el,closed_form=closed,implementation=impl,abs_diff=abs(closed-impl)))
    df=pd.DataFrame(rows)
    print(df.to_string(index=False))
    df.to_csv('shading_closed_form.csv',index=False)

if __name__=='__main__': main()
