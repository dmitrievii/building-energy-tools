"""F-Q4 strict scope of UTCI numerical reproducibility adjudication."""
import unittest
from copy import deepcopy
from scripts.compare_r223_utci import equivalent_raw,sensitivity_equivalent

class UTCICrossRuntime(unittest.TestCase):
    def fixture(self):
        return {"figure":{"data":[{"type":"heatmap","x":[1,2],"y":[3],"z":[[1,2]],"customdata":[[1.,2.]],"text":[["cold","warm"]]}],"layout":{"title":"UTCI"}},
                "context":{"page":"Outdoor Thermal Comfort"},"interpretation":"same"}
    def test_only_raw_values_can_differ(self):
        a=self.fixture();b=deepcopy(a);b["figure"]["data"][0]["customdata"][0][0]+=2e-13
        h={"figure":"a","arrays":"same","layout":"same","interpretation":"same"}
        j={**h,"figure":"b"}
        self.assertTrue(sensitivity_equivalent(a,b,h,j))
        self.assertFalse(sensitivity_equivalent(a,b,h,{**j,"arrays":"changed"}))
        for field,value in (("x",[1,3]),("z",[[2,2]]),("text",[["hot","warm"]]),("customdata",[[1.000001,2.]]),("customdata",[[None,2.]])):
            c=deepcopy(b);c["figure"]["data"][0][field]=value
            self.assertFalse(sensitivity_equivalent(a,c,h,j),field)
        c=deepcopy(b);c["figure"]["layout"]["title"]="changed"
        self.assertFalse(sensitivity_equivalent(a,c,h,j))
        c=deepcopy(b);c["interpretation"]="changed"
        self.assertFalse(sensitivity_equivalent(a,c,h,j))
    def test_shape_missing_and_tolerance(self):
        self.assertTrue(equivalent_raw([[None,1.]],[[None,1.+1e-12]]))
        self.assertFalse(equivalent_raw([[1.,2.]],[[1.],[2.]]))
        self.assertFalse(equivalent_raw([1.,None],[1.,0.]))
        self.assertFalse(equivalent_raw([100.],[100.+1e-9]))
        self.assertFalse(equivalent_raw([1.],["1"]))
