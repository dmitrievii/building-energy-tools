import csv, pathlib, collections
from shapely.geometry import Polygon, Point
root=pathlib.Path(__file__).parent
for mode in ('reference','adapted'):
 paths=collections.defaultdict(list); rows=[]
 for r in csv.reader((root/f'{mode}.csv').open()):
  if r[0]=='P' and r[3] in ('0','1'):paths[int(r[1]),int(r[2])].append(tuple(map(float,r[4:6])))
  if r[0]=='H':rows.append(r)
 assert len(rows)==8760
 polys={k:Polygon(v) for k,v in paths.items()}
 print(mode, 'polygons',len(polys),'invalid', [k for k,p in polys.items() if not p.is_valid])
 for z in (1,5,6,9,13,14,15,16):
  p=polys[z,0]; n=sum(p.contains(Point(float(r[4]),float(r[5])))!=(r[-1][z-1]=='1') for r in rows);print(z,'geometry mismatches',n);assert n==0
 for z in (10,11):
  lag,ref=(3,157.7287) if z==10 else (12,315.4574)
  n=sum((float(r[4])<20 and float(rows[(i-lag)%8760][7])>=ref and float(r[4])+int(float(rows[(i-lag)%8760][7])/ref)*50/9>=20)!=(r[-1][z-1]=='1') for i,r in enumerate(rows));print(z,'formula mismatches',n);assert n==0
 import math
 pts=[Point(float(r[4]),float(r[5])) for r in rows]; comfort=[polys[1,0].contains(p) for p in pts]
 upper=75*5/9-32*5/9 if mode=='reference' else 24
 for z in (2,3,4,7,8,12):
  n=0
  for i,r in enumerate(rows):
   t=float(r[4]); v=float(r[8]); g=polys[z,0].contains(pts[i]); yes=False
   if z==2:yes=g and float(r[6])>=315.4574
   if z in (3,4) and g:
    b=f=0;started=False
    for j in range(i-24,i):
     k=j%8760; temp=float(rows[k][4]); good=(temp<20 or comfort[k]) and temp<=upper-5/3
     if good:started=True;b+=1
     elif started and not comfort[k]:f+=1
    yes=b*(1 if z==3 else 2)>f
   if z==7:
    speed=min(300,v*2.236932*(900/33)**.14*(33/1200)**.22*88); delta=math.log(speed/40)/.3052883*5/9 if speed>0 else 0;yes=g and t-delta<=upper
   if z==8:yes=g
   if z==12:yes=(g or polys[12,1].contains(pts[i])) and v>=8.49376
   n+=yes!=(r[-1][z-1]=='1')
  print(z,'combined mismatches',n);assert n==0
