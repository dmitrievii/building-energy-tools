"""E2-Q4 actual bounded Atlas PDF and HTML export parity, without mock renderers."""
import argparse,io,json,subprocess,zipfile
from pathlib import Path
from html import escape
from qualify_r223_report import normalized
from qualify_r223_wind_nv import fixture,diagrams
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p66_export import generate_atlas,PDF_MODES

def main(out):
    out.mkdir(parents=True,exist_ok=True)
    df=fixture()
    wanted={"nv:Monthly","Directional suitability","nv_temperature_moisture","wind_speed_m_s:wind_classes"}
    selected=[d for d in diagrams() if d.id in wanted]
    assert len(selected)==len(wanted)
    results=[]
    for locale in SUPPORTED_LOCALES:
        context={"ige_locale":locale,"guide pressure Pa":94000.,"source":"E2 Atlas fixture"}
        expected={}
        for d in selected:
            fig,note=make_figure(d,df,context)
            apply_explorer_display(fig)
            title=fig.layout.title.text if locale!="en" else d.title
            expected[d.id]=(title,note)
        data,manifest,meta=generate_atlas(selected,df,context,mode=PDF_MODES[2],title="Climate Analyzer — E2 Atlas",per_page=1)
        assert all(m["status"]=="generated" for m in manifest),manifest
        assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
        (out/(locale+".zip")).write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            html="\n".join(z.read(n).decode("utf-8") for n in meta["html_files"])
        for k,(title,note) in expected.items():
            assert escape(title) in html,(locale,k,"HTML title")
            assert escape(note) in html,(locale,k,"HTML interpretation")
        pdf,manifest,meta=generate_atlas(selected,df,context,mode="Single PDF",title="Climate Analyzer — E2 Atlas",per_page=1)
        assert all(m["status"]=="generated" for m in manifest),manifest
        assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
        target=out/(locale+".pdf");target.write_bytes(pdf)
        subprocess.run(["pdftotext","-raw",str(target),str(out/(locale+".txt"))],check=True)
        fonts=subprocess.check_output(["pdffonts",str(target)],text=True)
        (out/(locale+"-fonts.txt")).write_text(fonts,encoding="utf-8")
        if locale!="en":assert "DejaVuSans" in fonts
        body=normalized((out/(locale+".txt")).read_text(encoding="utf-8"))
        for k,(title,note) in expected.items():
            assert normalized(title) in body,(locale,k,"PDF title")
            assert normalized(note) in body,(locale,k,"PDF interpretation")
            results.append({"locale":locale,"id":k,"PDF":"PASS","HTML":"PASS"})
            print("PASS Atlas PDF/HTML "+locale+":"+k,flush=True)
        (out/"summary.json").write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"PASS {len(results)} actual Atlas cases")

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--output",type=Path,required=True)
    main(p.parse_args().output)
