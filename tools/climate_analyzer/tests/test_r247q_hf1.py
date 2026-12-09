"""HF1: exact property reconciliation must reject unapproved changes."""
from copy import deepcopy
from scripts.mem_perf_r11_profile import reconcile

def test_only_approved_upright_scene_change():
    old={"data":[{"type":"surface","z":[[1.,2.]]}],"layout":{"scene":{"camera":{"eye":{"x":2}}}}}
    new=deepcopy(old)
    new["layout"]["scene"]["dragmode"]="turntable"
    new["layout"]["scene"]["camera"]["up"]={"x":0,"y":0,"z":1}
    receipt=reconcile("1:surface",old,new)
    assert receipt["qualified"] and not receipt["exact_historical_json"]
    assert {tuple(d["path"]) for d in receipt["changes"]}=={("layout","scene","dragmode"),("layout","scene","camera","up")}
    for bad in ({"x":0,"y":1,"z":0},None):
        changed=deepcopy(new);changed["layout"]["scene"]["camera"]["up"]=bad
        assert not reconcile("1:surface",old,changed)["qualified"]
    changed=deepcopy(new);changed["data"][0]["z"][0][0]=42
    assert not reconcile("1:surface",old,changed)["qualified"]
    changed=deepcopy(new);changed["layout"]["scene"]["camera"]["eye"]["x"]=3
    assert not reconcile("1:surface",old,changed)["qualified"]

def test_other_figures_require_exact_json():
    old={"data":[{"type":"heatmap","z":[[1,2]]}],"layout":{"title":{"text":"Original"}}}
    assert reconcile("1:heatmap",old,old)["qualified"]
    new=deepcopy(old);new["layout"]["title"]["text"]="Changed"
    assert not reconcile("1:heatmap",old,new)["qualified"]
