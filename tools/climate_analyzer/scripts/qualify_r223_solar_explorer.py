"""E3C-Q: all eight physical quantities, chart families, exact arrays and document parity."""
import argparse, json, subprocess
from copy import deepcopy
from html import escape
from pathlib import Path
import plotly.io as pio
from qualify_r223_report import normalized
from qualify_r223_atlas_solar import fixture
from qualify_r223_wind_nv import physical
from epw_climate_analyzer.p66_catalogue import Diagram,SOL,LABELS,UNITS,prepare_frame,G,N,D
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.solar_explorer import SOLAR_COLUMNS
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.aggregations import heatmap_default_statistic
from epw_climate_analyzer.p6_report_structure import standard_figure,report_figure
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content,validate_figure_interpretation

def diagrams():
    for c in sorted(SOLAR_COLUMNS):
        configs=[
            ("native",()),("profile",("Monthly",)),("percentile",("Monthly",)),
            ("time_series",("Monthly","Mean" if c.endswith("_pct") else "Total")),
            ("heatmap",("month","Hour of day",heatmap_default_statistic(c))),
            ("duration",("all",False,"hours")),("duration",("all",True,"probability")),
            ("histogram",("all",)),("box",("all",)),("violin",("all",)),
            ("diurnal",("Overlay","mean","P05–P95")),
            ("occurrence",("Hours","Mean")),("occurrence",("Percentage","Mean")),
            ("occurrence",("Days","Mean" if c.endswith("_pct") else "Total")),
            ("ridgeline",("Monthly","all")),("ridgeline",("Seasonal","all"))]
        for kind,args in configs:
            id="|".join(map(str,(c,kind,*args)))
            title=LABELS[c]+" · "+kind+" · "+" · ".join(map(str,args))
            yield Diagram(id,SOL,title,kind,c,UNITS[c],args)

def standard_cases(df,locale,context):
    # Exercise the actual standard report adapter for matching reference
    # configurations, rather than claiming these are default report entries.
    for c in (G,D,N):
        for kind,args in (("profile",("Monthly",)),("duration",("all",False,"hours")),("heatmap",("month","Hour of day","Mean"))):
            title=LABELS[c]+" · "+kind+(" · Monthly" if kind=="profile" else "")
            key="standard|"+c+"|"+kind
            f,note=standard_figure((key,SOL,title,c,UNITS[c],kind),df,context)
            atlas,atlas_note=make_figure(Diagram(key,SOL,title,kind,c,UNITS[c],args),df,context)
            apply_explorer_display(f);apply_explorer_display(atlas)
            assert note==atlas_note,(locale,key,"standard/Atlas interpretation")
            assert physical(f)==physical(atlas),(locale,key,"standard/Atlas numerical arrays")
            yield key,f,note,c==G

def main(out):
    out.mkdir(parents=True,exist_ok=True)
    df=prepare_frame(fixture());reference={};english={};results=[];items=[]
    selected=list(diagrams())
    assert len(selected)==128
    for locale in SUPPORTED_LOCALES:
        context={"ige_locale":locale,"guide pressure Pa":94000.,"duration quantile percentages":(),"source":"E3C-Q fixture"}
        for d in selected:
            fig,note=make_figure(d,df,context)
            apply_explorer_display(fig)
            assert note.strip(),(locale,d.id,"empty scientific text")
            if locale=="en":
                reference[d.id]=physical(fig);english[d.id]=note
            else:
                assert reference[d.id]==physical(fig),(locale,d.id,"scientific arrays")
                assert note!=english[d.id],(locale,d.id,"English fallback")
                assert (fig.layout.meta or {}).get("ige_i18n_interpretation_locale")==locale,(locale,d.id,"narrative provenance")
            item=snapshot(fig,{"source":"E3C-Q fixture","page":SOL,"capture locale":locale},note)
            assert validate_snapshot_content(item)
            results.append({"locale":locale,"id":d.id,"scientific_arrays":"PASS","snapshot":"PASS"})
            print("PASS Explorer "+locale+":"+d.id,flush=True)
        for key,fig,note,export in standard_cases(df,locale,context):
            item=snapshot(fig,{"source":"E3C-Q fixture","page":SOL,"capture locale":locale},note)
            assert validate_snapshot_content(item)
            if export:
                saved=pio.from_json(item["figure"])
                printed=report_figure(saved,width_pt=500,height_pt=320)
                assert validate_figure_interpretation(printed,note,require_binding=True)
                assert physical(saved)==physical(printed),(locale,key,"print arrays")
                items.append(item)
            results.append({"locale":locale,"id":key,"standard_atlas":"PASS"})
            print("PASS Standard/Atlas "+locale+":"+key,flush=True)
        (out/"summary.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    frozen=deepcopy(items)
    html=printable_html(items,"Climate Analyzer — Solar Explorer qualification","A4","Portrait").decode("utf-8")
    (out/"standard-report.html").write_text(html,encoding="utf-8")
    pdf=pdf_report(items,"Climate Analyzer — Solar Explorer qualification","A4","Portrait")
    target=out/"standard-report.pdf";target.write_bytes(pdf)
    subprocess.run(["pdftotext","-raw",str(target),str(out/"standard-report.txt")],check=True)
    body=normalized((out/"standard-report.txt").read_text(encoding="utf-8"))
    fonts=subprocess.check_output(["pdffonts",str(target)],text=True)
    (out/"fonts.txt").write_text(fonts,encoding="utf-8")
    assert "DejaVuSans" in fonts
    for item in items:
        assert escape(item["title"]) in html and escape(item["interpretation"]) in html
        assert normalized(item["title"]) in body and normalized(item["interpretation"]) in body
    assert items==frozen
    print("PASS",len(selected)*4,"Explorer cases,",36,"standard/Atlas cases,",len(items),"actual PDF/HTML cases",flush=True)

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--out",type=Path,required=True)
    main(p.parse_args().out)
