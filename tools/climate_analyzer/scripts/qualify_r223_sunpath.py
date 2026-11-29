"""E3D qualification: unchanged geometry, locale, web/Atlas/standard, real exports."""
from __future__ import annotations
import argparse,io,json,subprocess,zipfile
from pathlib import Path
from html import escape
from copy import deepcopy
import plotly.io as pio
from qualify_r223_report import normalized
from qualify_r223_wind_nv import physical
from epw_climate_analyzer.epw_parser import parse_epw
from epw_climate_analyzer.solar import add_solar_position
from epw_climate_analyzer.sun_path_views import solar_reference,sunpath_figure,classic_sun_path,technical_sun_path,sun_path_3d
from epw_climate_analyzer.solar_shading import thermal_overlay,overlay_shading_mask
from epw_climate_analyzer.p66_catalogue import Diagram,SOL,N,G,D
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p6_report_structure import standard_figure,report_figure
from epw_climate_analyzer.p6_report import snapshot,printable_html,pdf_report
from epw_climate_analyzer.p66_export import generate_atlas,PDF_MODES
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.i18n.sunpath import msg
from epw_climate_analyzer.figure_interpretation_contract import validate_snapshot_content,validate_figure_interpretation

GEOMETRY=dict(facade=180.,width=2.,height=1.5,overhang=.6,left_fin=.3,right_fin=.2)
CASES=[
    ("2D","None",{}),("2D",N,{}),("2D",G,{}),("2D",D,{}),
    ("2D","Outdoor temperature",{}),("2D","Solar benefit / risk",{}),
    ("Technical","None",{}),("Technical","Outdoor temperature",{}),
    ("Technical","Solar benefit / risk",{}),("3D","None",{}),
    ("2D",N,{"inverted":True,"hide_zero":True}),
    ("2D","Solar benefit / risk",{"cold":15.,"warm":28.,"inverted":True}),
    ("Technical","Solar benefit / risk",{"cold":15.,"warm":28.}),
    ("3D","None",{"show_cube":False}),
    ("2D","None",{"shading_geometry":GEOMETRY,"inverted":True}),
    ("Technical","None",{"shading_geometry":GEOMETRY}),
]
EXPORT_IDS={1,5,8,9}
def canonical(df,style,colour,kw):
    thermal=colour in ("Outdoor temperature","Solar benefit / risk")
    if style=="2D":
        fig=classic_sun_path(df,radiation_field=None if thermal or colour=="None" else colour,invert_zenith_axis=kw.get("inverted",False),hide_zero_radiation=kw.get("hide_zero",False))
    elif style=="Technical":fig=technical_sun_path(df)
    else:fig=sun_path_3d(df,show_cube=kw.get("show_cube",True))
    if thermal:thermal_overlay(fig,df,colour,cold=kw.get("cold",18.),warm=kw.get("warm",26.),technical=style=="Technical")
    if kw.get("shading_geometry"):overlay_shading_mask(fig,inverted=kw.get("inverted",False),technical=style=="Technical",**kw["shading_geometry"])
    return fig

def contract(fig):
    raw=json.loads(pio.to_json(fig))
    rows=physical(fig)
    for row,t in zip(rows,raw["data"]):
        for k in ("i","j","k","visible","mode","showlegend","connectgaps","uid"):
            if k in t:row[k]=t[k]
    layout=raw["layout"]
    return rows,{k:layout[k] for k in ("scene","uirevision") if k in layout}

def main(out,source):
    out.mkdir(parents=True,exist_ok=True)
    epw=parse_epw(source)
    raw=add_solar_position(epw.data,epw.location)
    df=raw.loc[raw.index.month==6].copy()
    assert solar_reference(df) is solar_reference(raw)
    assert len(solar_reference(df).months)==12
    baseline=[contract(canonical(df,*case)) for case in CASES]
    english={};results=[];atlas_count=0;standard_count=0;export_count=0
    for locale in SUPPORTED_LOCALES:
        context={"ige_locale":locale,"guide pressure Pa":94000.,"source":"Graz EPW — June sample"}
        selected=[];expected={};items=[]
        for i,(style,colour,kw) in enumerate(CASES):
            key=f"sunpath:{i:02d}"
            fig,note=sunpath_figure(df,style,colour,locale=locale,**kw)
            apply_explorer_display(fig)
            assert contract(fig)==baseline[i],(locale,key,"unchanged physical figure")
            if locale=="en":english[i]=note
            else:
                assert note!=english[i],(locale,key,"English fallback")
                assert fig.layout.meta["ige_i18n_interpretation_locale"]==locale
                from epw_climate_analyzer.i18n.shading_integration import msg as shading_msg,mask_key
                expected_title=shading_msg(mask_key(style,kw.get("inverted",False)),locale) if kw.get("shading_geometry") is not None else msg({"2D":"polar","Technical":"technical","3D":"dome"}[style],locale)
                assert fig.layout.title.text==expected_title,(locale,key,"localized title")
                assert any(t.showlegend and str(t.legendgroup).startswith("month-") for t in fig.data)
                assert all(not str(t.name).endswith(" 21") for t in fig.data if t.showlegend and str(t.legendgroup).startswith("month-"))
            item=snapshot(fig,{"source":context["source"],"page":SOL,"capture locale":locale},note)
            assert validate_snapshot_content(item)
            if not kw:
                d=Diagram(key,SOL,str(fig.layout.title.text),"sunpath_view",args=(style,colour))
                atlas,atlas_note=make_figure(d,df,context)
                apply_explorer_display(atlas)
                assert atlas_note==note and contract(atlas)==contract(fig),(locale,key,"Atlas parity")
                atlas_count+=1
                if i in EXPORT_IDS:
                    selected.append(d)
                    expected[key]=(fig.layout.title.text,note)
            if i==1:
                standard,standard_note=standard_figure(("sunpath",SOL,"Sun path",N,"Wh/m²","sunpath"),df,context)
                apply_explorer_display(standard)
                assert standard_note==note and contract(standard)==contract(fig),(locale,"Standard parity")
                standard_count+=1
                items.append(snapshot(standard,{"source":context["source"],"page":SOL,"capture locale":locale},standard_note))
            results.append({"locale":locale,"case":key,"physical":"PASS","snapshot":"PASS"})
            print("PASS E3D "+locale+":"+key,flush=True)
        for item in items:
            print_fig=report_figure(pio.from_json(item["figure"]),width_pt=500,height_pt=320)
            assert validate_figure_interpretation(print_fig,item["interpretation"],require_binding=True)
        frozen=deepcopy(items)
        html=printable_html(items,"Climate Analyzer — E3D standard sun path","A4","Portrait").decode("utf-8")
        (out/(locale+"-standard.html")).write_text(html,encoding="utf-8")
        pdf=pdf_report(items,"Climate Analyzer — E3D standard sun path","A4","Portrait")
        target=out/(locale+"-standard.pdf");target.write_bytes(pdf)
        subprocess.run(["pdftotext","-raw",str(target),str(out/(locale+"-standard.txt"))],check=True)
        text=normalized((out/(locale+"-standard.txt")).read_text(encoding="utf-8"))
        for item in items:
            assert escape(item["interpretation"]) in html
            assert normalized(item["interpretation"]) in text
        assert items==frozen
        data,manifest,meta=generate_atlas(selected,df,context,mode=PDF_MODES[2],title="Climate Analyzer — E3D sun path",per_page=1)
        assert all(m["status"]=="generated" for m in manifest),manifest
        assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
        (out/(locale+"-atlas.zip")).write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            html="\n".join(z.read(n).decode("utf-8") for n in meta["html_files"])
        for key,(title,note) in expected.items():
            assert escape(title) in html,(locale,key,"HTML title")
            assert escape(note) in html,(locale,key,"HTML interpretation")
        pdf,manifest,meta=generate_atlas(selected,df,context,mode="Single PDF",title="Climate Analyzer — E3D sun path",per_page=1)
        assert all(m["status"]=="generated" for m in manifest),manifest
        assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
        target=out/(locale+"-atlas.pdf");target.write_bytes(pdf)
        subprocess.run(["pdftotext","-raw",str(target),str(out/(locale+"-atlas.txt"))],check=True)
        fonts=subprocess.check_output(["pdffonts",str(target)],text=True)
        (out/(locale+"-atlas-fonts.txt")).write_text(fonts,encoding="utf-8")
        if locale!="en":assert "DejaVuSans" in fonts
        text=normalized((out/(locale+"-atlas.txt")).read_text(encoding="utf-8"))
        for key,(title,note) in expected.items():
            assert normalized(title) in text,(locale,key,"PDF title")
            assert normalized(note) in text,(locale,key,"PDF interpretation")
        export_count+=len(expected)+len(items)
        (out/"summary.json").write_text(json.dumps({"cases":results,"atlas_parity":atlas_count,"standard_parity":standard_count,"actual_pdf_html_cases":export_count},ensure_ascii=False,indent=2),encoding="utf-8")
    print(f"PASS {len(results)} sun-path configurations, {atlas_count} Atlas parity, {standard_count} standard parity, {export_count} actual PDF/HTML cases",flush=True)
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--source",type=Path,required=True)
    a=p.parse_args();main(a.out,a.source)
