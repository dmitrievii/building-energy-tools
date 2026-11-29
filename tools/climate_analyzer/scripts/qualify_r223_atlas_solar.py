"""E3A actual solar Atlas PDF/HTML and shared scientific interpretation qualification."""
import argparse,io,json,subprocess,zipfile
from pathlib import Path
from html import escape
from qualify_r223_report import normalized
import numpy as np
from qualify_r223_wind_nv import fixture as weather_fixture,physical
from epw_climate_analyzer.p66_catalogue import Diagram,SOL,prepare_frame,G,N,D
from epw_climate_analyzer.monthly_radiation import monthly_source_irradiation,monthly_radiation_chart,available_source_quantities,monthly_rose_years
from epw_climate_analyzer.facade_orientation import orientation_period_components,orientation_components_chart
from epw_climate_analyzer.solar_findings import solar_figure_interpretation,facade_figure_interpretation
from epw_climate_analyzer.i18n.solar import monthly_display,facade_display

def fixture():
    df=weather_fixture()
    h=np.asarray(df.index.hour,dtype=float)
    elevation=np.maximum(0.,60.*np.sin(np.pi*(h-6.)/12.))
    daylight=(h>6.)&(h<18.)
    df["solar_apparent_zenith_deg"]=np.where(daylight,90.-elevation,100.)
    df["solar_azimuth_deg"]=np.where(daylight,90.+(h-6.)*15.,0.)
    df["solar_elevation_deg"]=np.where(daylight,elevation,-10.)
    df["direct_normal_radiation_wh_m2"]=np.where(daylight,500.,0.)
    df["diffuse_horizontal_radiation_wh_m2"]=np.where(daylight,100.,0.)
    df["global_horizontal_radiation_wh_m2"]=df["diffuse_horizontal_radiation_wh_m2"]+df["direct_normal_radiation_wh_m2"]*np.maximum(0.,np.cos(np.deg2rad(df["solar_apparent_zenith_deg"])))
    return df

def diagrams():
    for style in ("Bar chart","Line chart","Monthly rose"):
        yield Diagram("solar:monthly:"+style,SOL,"Monthly source irradiation · "+style,"monthly_radiation",args=(style,))
    for style in ("Bar chart","Solar rose"):
        yield Diagram("solar:facade:"+style,SOL,"Façade irradiation · "+style,"facade",args=(style,))
    yield Diagram("solar:explorer:ghi",SOL,"Global horizontal irradiation · histogram","histogram",column=G,unit="Wh/m²",args=("all",))
    yield Diagram("solar:explorer:fraction",SOL,"Diffuse fraction · occurrence · Hours","occurrence",column="diffuse_radiation_fraction_pct",unit="%",args=("Hours","Mean"))
    yield Diagram("solar:explorer:poa",SOL,"Reference vertical POA · Monthly · Total","time_series",column="poa_global_wh_m2",unit="Wh/m²",args=("Monthly","Total"))

def website_figure(d,df,locale):
    style=d.args[0]
    if d.kind in ("histogram","occurrence","time_series"):
        from epw_climate_analyzer import charts as ch,extended_visualization as ex
        from epw_climate_analyzer.aggregations import native_interval_hours
        from epw_climate_analyzer.profile_interpretation import generic_figure_interpretation,profile_interpretation
        from epw_climate_analyzer.i18n.solar_explorer import mark_atlas
        if d.kind=="histogram":
            fig=ch.histogram_chart(df,d.column,d.title,d.unit,bins=40)
        elif d.kind=="occurrence":
            edges=ex.occurrence_default_edges(df[d.column].dropna(),d.column,basis="Hours",daily_stat="Mean",interval_hours=native_interval_hours(df))
            fig=ex.occurrence_figure(ex.occurrence_table(df,d.column,edges,basis="Hours",daily_stat="Mean"),d.unit,"Hours")
            fig.update_layout(title=d.title)
        else:
            fig=ch.time_series_profile_chart(df,d.column,"Monthly",d.title,d.unit,"Total")
        if d.kind=="time_series":
            note=profile_interpretation(df,fig,d.kind,domain=SOL,column=d.column,title=d.title,args=d.args,locale=locale)
        else:
            note=generic_figure_interpretation(df,fig,d.kind,domain=SOL,column=d.column,args=d.args,locale=locale)
        if locale!="en":mark_atlas(fig,d.column,d.kind,locale,d.args)
        return fig,note
    if d.kind=="monthly_radiation":
        table=monthly_source_irradiation(df,available_source_quantities(df))
        years=monthly_rose_years(table)
        fig=monthly_radiation_chart(table,style=style,rose_year=years[-1] if years and style=="Monthly rose" else None)
        note=solar_figure_interpretation(df,fig,"monthly_radiation",locale=locale)
        return monthly_display(fig,locale),note
    data,flat=orientation_period_components(df,tilt_deg=90.)
    fig=orientation_components_chart(data,flat,tilt_deg=90.,style=style,selected=())
    note=facade_figure_interpretation(fig,tilt_deg=90.,locale=locale)
    return facade_display(fig,locale),note
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.p66_render import make_figure
from epw_climate_analyzer.p66_export import generate_atlas,PDF_MODES

def main(out):
    out.mkdir(parents=True,exist_ok=True)
    df=prepare_frame(fixture())
    selected=list(diagrams())
    assert len(selected)==8
    results=[];canonical={};notes_en={}
    for locale in SUPPORTED_LOCALES:
        context={"ige_locale":locale,"guide pressure Pa":94000.,"source":"E3A solar fixture"}
        expected={}
        for d in selected:
            fig,note=make_figure(d,df,context)
            apply_explorer_display(fig)
            web,web_note=website_figure(d,df,locale)
            apply_explorer_display(web)
            assert web_note==note,(locale,d.id,"Website/Atlas scientific interpretation parity")
            if locale=="en":canonical[d.id]=physical(fig);notes_en[d.id]=note
            else:
                assert physical(fig)==canonical[d.id],(locale,d.id,"Scientific arrays")
                assert note!=notes_en[d.id],(locale,d.id,"English fallback")
            title=fig.layout.title.text if locale!="en" else d.title
            expected[d.id]=(title,note)
        data,manifest,meta=generate_atlas(selected,df,context,mode=PDF_MODES[2],title="Climate Analyzer — E3A Solar Atlas",per_page=1)
        assert all(m["status"]=="generated" for m in manifest),manifest
        assert meta["calculation_notes"]=={k:v[1] for k,v in expected.items()}
        (out/(locale+".zip")).write_bytes(data)
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            html="\n".join(z.read(n).decode("utf-8") for n in meta["html_files"])
        for k,(title,note) in expected.items():
            assert escape(title) in html,(locale,k,"HTML title")
            assert escape(note) in html,(locale,k,"HTML interpretation")
        pdf,manifest,meta=generate_atlas(selected,df,context,mode="Single PDF",title="Climate Analyzer — E3A Solar Atlas",per_page=1)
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
