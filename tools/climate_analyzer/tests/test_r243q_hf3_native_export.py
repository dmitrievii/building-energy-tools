"""R2.43Q HF3: source export and metadata presentation regression gates."""
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
import ast
import pandas as pd
import pyarrow as pa
import pytest
from epw_climate_analyzer.i18n.runtime import historical_metadata_table,historical_table
from epw_climate_analyzer.i18n import set_locale
from epw_climate_analyzer.i18n.widgets import localized_scalar
from epw_climate_analyzer.native_calendar_ui import render_native_download

@pytest.mark.parametrize("locale",["en","de","es","ru"])
def test_mixed_station_and_temporal_metadata_are_arrow_safe(locale):
    state={};set_locale(state,locale)
    table=pd.DataFrame({"Field":["Station","Latitude","Source records in loaded interval","Elevation"],
                        "Value":["Wien Hohe Warte",48.248,1008,None]})
    before=table.copy(deep=True)
    view=historical_metadata_table(state,table)
    assert view.iloc[:,1].iloc[:3].tolist()==["Wien Hohe Warte","48.248","1008"]
    assert pd.isna(view.iloc[:,1].iloc[-1])
    pa.Table.from_pandas(view,preserve_index=False)
    pd.testing.assert_frame_equal(table,before)
    numeric=pd.DataFrame({"Value":[1.25,2.5]})
    assert historical_table(state,numeric).iloc[:,0].dtype==numeric.Value.dtype

@pytest.mark.parametrize("locale,label",[("en","Download native CSV"),("de","Originaldaten als CSV"),
                                       ("es","Descargar CSV original"),("ru","Скачать исходный CSV")])
@pytest.mark.parametrize("cadence",["10min","h","D","MS","YS"])
def test_native_download_preserves_source_data(locale,label,cadence):
    ix=pd.date_range("2020-01-01",periods=3,freq=cadence,tz="UTC")
    frame=pd.DataFrame({"liquid_precipitation_depth_mm":[0.,float("nan"),3.4],
                        "quality_flag__rr":[10,20,30]},index=ix)
    before=frame.copy(deep=True)
    dataset=SimpleNamespace(data=frame,climate_id="geosphere:example:105")
    class Surface:
        def __init__(self):self.session_state={};set_locale(self.session_state,locale)
        def download_button(self,label,body,**kw):self.payload=(label,body,kw)
    st=Surface();render_native_download(st,dataset)
    shown,body,kw=st.payload
    assert shown==label and kw["file_name"]=="geosphere_example_105.csv"
    assert kw["key"]=="r243q_native_source_csv" and kw["on_click"]=="ignore"
    restored=pd.read_csv(BytesIO(body))
    assert pd.DatetimeIndex(pd.to_datetime(restored.timestamp,utc=True)).equals(ix)
    pd.testing.assert_frame_equal(restored.drop(columns="timestamp").set_axis(ix),frame)
    pd.testing.assert_frame_equal(frame,before)

def test_both_production_quality_routes_use_common_native_download():
    root=Path(__file__).resolve().parents[1]
    app=ast.parse((root/"app.py").read_text(encoding="utf-8"))
    fn=next(n for n in app.body if isinstance(n,ast.FunctionDef) and n.name=="render_canonical_data_quality")
    calls=[n for n in ast.walk(fn) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name)]
    exports=[n for n in calls if n.func.id=="render_native_download"]
    assert len(exports)==1 and [a.id for a in exports[0].args]==["st","dataset"]
    assert sum(n.func.id=="historical_metadata_table" for n in calls)==2
    source=(root/"epw_climate_analyzer/native_calendar_ui.py").read_text(encoding="utf-8")
    assert "    render_native_download(st,dataset)" in source

def test_new_scalar_has_single_initial_value_authority():
    state={}
    class Area:
        def slider(self,label,*args,key,value,on_change,**kw):
            assert key not in state
            state[key]=value
    assert localized_scalar(Area(),state,"slider","Width",10,100,key="width",default=85)==85
    assert state["width"]==state["width__i18n_en"]==85


def test_reviewed_runtime_adapter_preserves_localized_message_contracts(tmp_path):
    from scripts.r223_adapter_review import Contracts
    from epw_climate_analyzer.i18n import get_translator
    from epw_climate_analyzer.i18n import runtime
    root=Path(__file__).resolve().parents[1]
    module="epw_climate_analyzer.i18n.runtime"
    contracts=Contracts(root)
    assert contracts.contract(module,"historical_message")==("prefix_state","historical.")
    assert contracts.contract(module,"diagnostics_text")==("prefix_state","diagnostics.")
    for locale in ("en","de","es","ru"):
        state={};set_locale(state,locale)
        translator=get_translator(locale)
        for prefix,fn in (("historical.",runtime.historical_message),
                          ("diagnostics.",runtime.diagnostics_text)):
            keys=[key for key,entry in translator.schema.items()
                  if key.startswith(prefix) and not entry["fields"]]
            assert keys
            for key in keys:
                assert fn(state,key[len(prefix):])==translator.render(key)
    # Exact blob admission remains fail-closed when the reviewed module changes.
    candidate=tmp_path/"epw_climate_analyzer/i18n/runtime.py"
    candidate.parent.mkdir(parents=True)
    source=Path(runtime.__file__).read_bytes()
    candidate.write_bytes(source+b"\n# unreviewed modification\n")
    unreviewed=Contracts(tmp_path)
    assert unreviewed.contract(module,"historical_message") is None
    assert unreviewed.contract(module,"diagnostics_text") is None
