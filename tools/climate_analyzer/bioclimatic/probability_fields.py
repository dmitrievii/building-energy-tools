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
