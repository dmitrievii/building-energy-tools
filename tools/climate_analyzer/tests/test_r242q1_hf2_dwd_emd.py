from io import BytesIO
from zipfile import ZipFile
from types import SimpleNamespace
import pandas as pd
from epw_climate_analyzer.dwd_time import read_time_spans,qualify_hourly_clock
from epw_climate_analyzer import dwd

EMD=("Daten der Erdbodentemperatur aus dem Archiv des eMD (EMDS) von 1951-1991 "
     "(3,4 Terminwerte:01,07,13,19 MEZ und synoptische Haupttermine:01,04,07,10,13,16,19,22 MEZ)")
def make_zip(origin=EMD):
    b=BytesIO()
    with ZipFile(b,"w") as z:
        z.writestr("Metadaten_Parameter_eb_stunde_01048.txt",
            "1048;19760409;19911031;Dresden-Klotzsche;V_TE002;Temperatur im Erdboden in 2 cm Tiefe;°C;"+origin+";Stundenwerte\n")
    return b.getvalue()

def test_exact_emd_soil_terms_admit_shifted_hours_only():
    with ZipFile(BytesIO(make_zip())) as z:spans=read_time_spans(z,"01048")
    assert len(spans)==1 and spans[0].allowed_hours==(1,4,7,10,13,16,19,22)
    stamps=pd.Series(pd.to_datetime(["1980-01-01T01:00Z","1980-01-01T02:00Z","1980-01-01T22:00Z"],utc=True))
    labels,ok,zones=qualify_hourly_clock(stamps,"V_TE002",spans,dwd.HOURLY_MIN_UTC)
    assert ok.tolist()==[True,False,True]
    assert labels.dt.hour.tolist()==[0,1,21]
    assert zones.iloc[0]=="MEZ_timestamp_emd_soil"

def test_other_soil_mez_moz_termin_values_remain_unqualified():
    with ZipFile(BytesIO(make_zip("Erdbodentemperaturen an den drei Klimaterminen (07, 14, 21 MOZ, ab 01.01.1987 um 07:30,14:30,21:30 MEZ)"))) as z:
        spans=read_time_spans(z,"01048")
    stamps=pd.Series(pd.to_datetime(["1980-01-01T07:00Z"],utc=True))
    _,ok,_=qualify_hourly_clock(stamps,"V_TE002",spans,dwd.HOURLY_MIN_UTC)
    assert not ok.any()
