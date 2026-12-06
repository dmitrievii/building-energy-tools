from types import SimpleNamespace
import pytest
import pandas as pd
from epw_climate_analyzer.measured_native_names import at_names,swiss_names
from epw_climate_analyzer.measured_variable_table import Row,name,localized_names,field_name,at_rows
from epw_climate_analyzer import measured_science as science

@pytest.mark.parametrize("suffix,roman",(("i","I"),("ii","II"),("iii","III")))
def test_observation_term_is_retained_in_all_languages(suffix,roman):
    code="tl_"+suffix
    source="Lufttemperatur 2m zum Beobachtungstermin "+roman
    row=Row(code,"°C","","provider_defined",source,provider="geosphere")
    n=localized_names(row)
    assert n and len(n)==4 and all(x.endswith(roman) for x in n)
    assert n[0]=="Air temperature at 2 m — observation term "+roman
    assert n[3]=="Температура воздуха на высоте 2 м — срок наблюдения "+roman
    idx=pd.date_range("2024-01-01",periods=2,freq="D",tz="UTC")
    frame=pd.DataFrame({code:[1.,2.]},index=idx)
    frame.attrs.update(canonical_native_resolution="daily",geosphere_parameter_metadata={code:dict(unit="°C",description=source,long_name=source)},
        r235_provider_binding={"provider":"geosphere","resolution":"daily","fields":[dict(native_id=code,output_column=code)]})
    ds=SimpleNamespace(data=frame,climate_id="geosphere:fixture")
    fs,refused=science.fields(ds)
    assert not refused
    assert all(field_name(ds,fs[code],loc)==name(row,loc) for loc in ("en","de","es","ru"))

def test_depth_threshold_and_date_names_not_collapsed():
    assert "110 cm" in at_names("Erdbodentemperatur -110cm Mittelwert")[0]
    assert "minimum" in at_names("Erdbodentemperatur -10cm Minimalwert")[0]
    assert "date of maximum" in at_names("Erdbodentemperatur -10cm Tag Maximalwert")[0]
    assert ">=0.1" in at_names("Niederschlag Tage >=0.1 und <=2.4mm")[0]
    assert ">= 50 mm" in at_names("Tage mit Niederschlagsmenge >= 50 mm")[0]
    assert at_names("Unbekannte experimentelle Messgröße") is None

def test_swiss_native_source_semantics():
    n=swiss_names("Air temperature 2 m above ground; deviation of the homogeneous monthly mean of the daily maxima to the norm 9120",
                 "Abweichung des homogenisierten Monatsmittels der Tagesmaxima zur Norm 9120")
    assert n and "1991–2020" in n[3] and "суточных максимумов" in n[3]
    assert "3 с" in swiss_names("Gust peak (three seconds); hourly maximum in m/s","Böenspitze (3 s)")[3]


def test_dwd_rskf_same_label_for_table_and_loaded_field():
    table=Row("RSKF","code","precipitation_form","category","Niederschlagsform",provider="dwd")
    field=Row("RSKF","code","dwd_daily_kl_precipitation_form","category","RSKF",provider="dwd")
    assert localized_names(table)==localized_names(field)
    assert localized_names(field)==("Precipitation form","Niederschlagsform","Forma de precipitación","Вид осадков")

def test_r243a_b_combined_native_translation_and_plot_extent():
    from epw_climate_analyzer.observed_plot_range import observed_plot_frame
    from epw_climate_analyzer.measured_canonical import project,normalized_export
    source="Lufttemperatur 2m zum Beobachtungstermin I"
    code="tl_i"
    idx=pd.to_datetime(["1800-01-01","1850-01-01","1850-01-02","1850-01-03","2026-01-01"],utc=True)
    data=pd.DataFrame({code:[float("nan"),0.,float("nan"),-2.,float("nan")]},index=idx)
    data.attrs["geosphere_parameter_metadata"]={code:dict(unit="°C",description=source,long_name=source)}
    ds=SimpleNamespace(data=data,climate_id="geosphere:fixture")
    field=science.Field(code,"geosphere_native_daily_tl_i","°C","sample","daily","published",
                        data[code],native_title=source,native_only=True)
    raw=project(field);before=normalized_export(raw,field)
    view=observed_plot_frame(raw,field.quantity)
    assert view.index.equals(idx[1:4]) and view[field.quantity].isna().tolist()==[False,True,False]
    assert field_name(ds,field,"ru")=="Температура воздуха на высоте 2 м — срок наблюдения I"
    assert normalized_export(raw,field)==before
