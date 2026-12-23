"""Duration-weighted empirical strategy fields, independent of plotting."""
from dataclasses import dataclass
import math
from bisect import bisect_right

@dataclass
class Cell:
    applicable: float = 0.
    rejected: float = 0.
    indeterminate: float = 0.
    @property
    def evaluated(self):
        return self.applicable+self.rejected
    @property
    def probability(self):
        return self.applicable/self.evaluated if self.evaluated else None

def aggregate_field(x,y,flags,durations,x_edges,y_edges):
    """Bin canonical interval classifications. Final upper edge is inclusive.
    No observations or exclusively indeterminate observations imply no probability.
    Return cells and duration accounting, including excluded coordinates.
    """
    x,y,flags,durations=map(tuple,(x,y,flags,durations))
    if len({len(x),len(y),len(flags),len(durations)})!=1:
        raise ValueError("interval alignment mismatch")
    x_edges,y_edges=tuple(x_edges),tuple(y_edges)
    for edges in (x_edges,y_edges):
        if len(edges)<2 or not all(math.isfinite(v) for v in edges) or any(a>=b for a,b in zip(edges,edges[1:])):
            raise ValueError("invalid bin edges")
    cells={}
    total=excluded=0.
    for a,b,flag,dt in zip(x,y,flags,durations):
        if not math.isfinite(dt) or dt<=0:
            raise ValueError("invalid interval duration")
        if flag is not True and flag is not False and flag is not None:
            raise ValueError("invalid classification")
        total+=dt
        if not (math.isfinite(a) and math.isfinite(b) and x_edges[0]<=a<=x_edges[-1] and y_edges[0]<=b<=y_edges[-1]):
            excluded+=dt
            continue
        i=min(bisect_right(x_edges,a)-1,len(x_edges)-2)
        j=min(bisect_right(y_edges,b)-1,len(y_edges)-2)
        cell=cells.setdefault((i,j),Cell())
        if flag is True:cell.applicable+=dt
        elif flag is False:cell.rejected+=dt
        else:cell.indeterminate+=dt
    return cells,{"period_hours":total,"excluded_hours":excluded}

def supported_contour_quads(cells,nx,ny):
    """Only permit interpolation between four observed, evaluated cell centers.
    Return indices and corner probabilities; no extrapolation across gaps.
    """
    for j in range(ny-1):
        for i in range(nx-1):
            keys=((i,j),(i+1,j),(i+1,j+1),(i,j+1))
            if all(k in cells and cells[k].probability is not None for k in keys):
                yield i,j,tuple(cells[k].probability for k in keys)

def conservation(cells,account):
    """Duration balance including excluded coordinates."""
    return math.fsum([account["excluded_hours"]]+[
        v for c in cells.values() for v in (c.applicable,c.rejected,c.indeterminate)
    ])-account["period_hours"]

def contour_segments(cells,x_edges,y_edges,level):
    """Piecewise-linear isolines on supported cell-center quads.
    Fixed diagonal triangulation; equality belongs to the upper half-space.
    No interpolation through missing or indeterminate-only cells.
    """
    if not math.isfinite(level) or not 0<=level<=1:
        raise ValueError("invalid probability level")
    xs=[(a+b)/2 for a,b in zip(x_edges,x_edges[1:])]
    ys=[(a+b)/2 for a,b in zip(y_edges,y_edges[1:])]
    seen=set()
    for i,j,values in supported_contour_quads(cells,len(xs),len(ys)):
        pts=((xs[i],ys[j]),(xs[i+1],ys[j]),(xs[i+1],ys[j+1]),(xs[i],ys[j+1]))
        for tri in ((0,1,2),(0,2,3)):
            crossings=[]
            for a,b in zip(tri,tri[1:]+tri[:1]):
                if (values[a]>=level)==(values[b]>=level):continue
                if a>b:a,b=b,a
                f=(level-values[a])/(values[b]-values[a])
                crossings.append(tuple(u+f*(v-u) for u,v in zip(pts[a],pts[b])))
            if len(crossings)==2 and crossings[0]!=crossings[1]:
                segment=tuple(sorted(crossings))
                if segment not in seen:
                    seen.add(segment)
                    yield segment
