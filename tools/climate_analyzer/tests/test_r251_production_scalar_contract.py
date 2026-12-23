import numpy as np
from bioclimatic.applicability import Hour
from bioclimatic.field_integration import ClassifiedClimate
from bioclimatic.probability_fields import conservation

def test_numpy_climate_all_strategy_contract():
    rng=np.random.default_rng(251)
    rows=np.column_stack((rng.uniform(-10,45,8760),rng.uniform(.001,.025,8760),rng.uniform(0,1000,8760),rng.uniform(0,1000,8760),rng.uniform(0,15,8760)))
    rows[::97,2:]=np.nan
    native=ClassifiedClimate.build([Hour(*row) for row in rows],cyclic=True)
    scalar=ClassifiedClimate.build([Hour(*map(float,row)) for row in rows],cyclic=True)
    assert native.flags==scalar.flags
    for a,d,c in native.flags:
        assert all(v is None or type(v) is bool for v in (*a.values(),*d.values(),c))
    for z in range(1,17):
        for mode in ('independent','residual'):
            for coordinate in ('td','id'):
                cells,account=native.field(z,[-100,200], [0,40],coordinate,mode)
                assert conservation(cells,account)==0
                assert account['period_hours']==8760
