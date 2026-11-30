"""Integrated comparison scientific and actual Unicode report export evidence."""
from pathlib import Path
import json,subprocess
from copy import deepcopy
from html import escape
import numpy as np
from test_i18n_comparison_solar_wind import climate,physical
from epw_climate_analyzer.comparison_summary import summary_ledger,ranking_result
from epw_climate_analyzer.comparison_profiles import profile_result,T,W
from epw_climate_analyzer.comparison_solar_wind import energy_result,wind_rose_result,G
from epw_climate_analyzer.comparison_design import nv_result,nv_rank_result,difference_result,difference_ledger,difference_matrix_result
from epw_climate_analyzer.passive_comparison import grouped_result
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content
from qualify_r223_report import normalized

def main():
    out=Path("artifacts/i18n/comparison-report");out.mkdir(parents=True,exist_ok=True)
    c=[climate("Graz",60),climate("Madrid",15),climate("München",30,True)]
    c[2].data["humidity_ratio_g_kg"]=np.nan
    a,b=c[:2];ref=a.display_name;target=b.display_name
    ledger=difference_ledger(c,ref)
    for k in ("Annual GHI [kWh/m²]","Natural ventilation hours [h]","HDD18 [K·h]"):
        row=ledger[(ledger.Climate==target)&(ledger.metric==k)].iloc[0]
        np.testing.assert_allclose(row.delta,0,atol=1e-10)
    assert ledger[(ledger.Climate=="München")&(ledger.metric=="Annual GHI [kWh/m²]")].delta.isna().all()
    table,cov=summary_ledger(c)
    builds={
        "summary":lambda l:ranking_result(table,"Annual mean T [°C]",ref,coverage=cov,locale=l),
        "temperature":lambda l:profile_result(c,T,"mean","Overlay",ref,locale=l),
        "humidity":lambda l:profile_result(c,W,"mean","Overlay",ref,locale=l),
        "solar":lambda l:energy_result(c,G,"Overlay",ref,locale=l),
        "wind":lambda l:wind_rose_result(c,locale=l),
        "nv":lambda l:nv_result(c,"monthly",ref,locale=l),
        "nv_rank":lambda l:nv_rank_result(c,"Comfort hours [h]",ref,locale=l),
        "passive":lambda l:grouped_result(c,locale=l),
        "difference":lambda l:difference_result(c,"compare.ghi",ref,target,locale=l),
        "difference_matrix":lambda l:difference_matrix_result(c,ref,locale=l),
    }
    refs={};notes={};results=[]
    for loc in ("en","de","es","ru"):
        items=[]
        for key,build in builds.items():
            f,n=build(loc)[:2]
            if loc=="en":refs[key]=physical(f);notes[key]=n
            else:
                assert refs[key]==physical(f),(key,loc)
                assert notes[key]!=n,(key,loc)
            item=snapshot(f,{"page":"Compare Climates","source":"Graz; Madrid; München","compared sources":"controlled fixtures","reference":ref,"capture locale":loc},n)
            assert validate_snapshot_content(item)
            items.append(item)
        ledger.to_csv(out/"reference-ledger.csv",index=False)
        frozen=deepcopy(items)
        html=printable_html(items,"Climate Analyzer — E9-Q","A4","Landscape").decode("utf-8")
        (out/(loc+".html")).write_text(html,encoding="utf-8")
        target_path=out/(loc+".pdf");target_path.write_bytes(pdf_report(items,"Climate Analyzer — E9-Q","A4","Landscape"))
        subprocess.run(["pdftotext","-raw",str(target_path),str(out/(loc+".txt"))],check=True)
        body=normalized((out/(loc+".txt")).read_text(encoding="utf-8"))
        for item in items:
            assert escape(item["interpretation"]) in html,(loc,item["title"],"HTML")
            assert normalized(item["interpretation"]) in body,(loc,item["title"],"PDF")
        assert items==frozen
        results.extend({"locale":loc,"case":k,"status":"PASS"} for k in builds)
        (out/"summary.json").write_text(json.dumps(results,ensure_ascii=False,indent=2))
    print("PASS",len(results),"localized comparison report cases",flush=True)
if __name__=="__main__":main()
