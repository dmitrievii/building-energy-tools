import numpy as np
from bioclimatic.applicability import Hour
from bioclimatic.field_integration import ClassifiedClimate
from bioclimatic.probability_fields import conservation

def test_numpy_provider_all_strategies():
    rows=np.array([[t,w,g,d,v] for t in (5,18,22,28,35)
                   for w in (.002,.008,.015)
                   for g,d,v in ((500,600,10),(0,0,0),(np.nan,np.nan,np.nan))])
    hours=[Hour(*row) for row in rows]*3
    assert all(type(h.temperature) is float for h in hours)
    climate=ClassifiedClimate.build(hours)
    for mode in ('independent','residual'):
        for strategy in range(1,17):
            for coord,edges in [('td',[-50,100]),('id',[-100,200])]:
                pts=climate.points(strategy,coord,mode)
                assert all(p[3] is None or type(p[3]) is bool for p in pts)
                cells,account=climate.field(strategy,edges,[0,40],coord,mode)
                assert conservation(cells,account)==0
                assert account['period_hours']==len(hours)
