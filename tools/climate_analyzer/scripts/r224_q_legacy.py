"""Compare exact legacy suite outcomes against the frozen HF2 worktree."""
import json,sys,unittest
from pathlib import Path
MODULES="""test_psychrometric_redesign_0_7_4 test_psychrometric_integration_0_7_4_1
test_psychrometric_runtime_guard_0_7_4_2 test_psychrometric_reference_pressure_0_7_4_3
test_psychrometric_representation_0_7_4_3 test_psychrometric_comparison_overlays_0_7_4_5
test_pressure_precipitation_contract test_cadence_frequency_visuals""".split()
class Result(unittest.TestResult):
    def __init__(self):super().__init__();self.ids={}
    def addSuccess(self,test):super().addSuccess(test);self.ids[test.id()]="PASS"
    def addFailure(self,test,err):super().addFailure(test,err);self.ids[test.id()]="FAIL"
    def addError(self,test,err):super().addError(test,err);self.ids[test.id()]="ERROR"
    def addSkip(self,test,reason):super().addSkip(test,reason);self.ids[test.id()]="SKIP"
if __name__=="__main__":
    result=Result()
    unittest.defaultTestLoader.loadTestsFromNames(MODULES).run(result)
    Path(sys.argv[1]).write_text(json.dumps(result.ids,indent=2,sort_keys=True))
    print(json.dumps(result.ids,indent=2,sort_keys=True))
    assert result.testsRun==40 and not result.errors
