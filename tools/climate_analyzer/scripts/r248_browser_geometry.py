"""Produce real canonical overlay figures for responsive browser geometry tests."""
import json
from pathlib import Path
import pandas as pd
import numpy as np
from epw_climate_analyzer.i18n import SUPPORTED_LOCALES
from epw_climate_analyzer.i18n.public_surface import overlay_display
from epw_climate_analyzer.i18n.explorer import apply_explorer_display
from epw_climate_analyzer.timeseries import OverlaySeries,build_overlay_figure
from epw_climate_analyzer.temporal_filtering import INTERANNUAL_OVERLAY,CHRONOLOGICAL,with_time_basis
from epw_climate_analyzer.chart_presentation import ChartPresentationSettings,apply_chart_presentation,_space_external_legends,responsive_external_labels

def main():
    out=Path("artifacts/r248-geometry")
    out.mkdir(parents=True,exist_ok=True)
    index=pd.date_range("2020-01-01",periods=24,freq="MS")
    t=np.arange(24)
    frame=pd.DataFrame({"dry_bulb_temperature_c":10+8*np.sin(t*np.pi/6),"dew_point_temperature_c":5+5*np.sin(t*np.pi/6),"ground_temperature_0_20m_c":12+3*np.sin(t*np.pi/6)},index=index)
    frame.attrs["canonical_native_resolution"]="monthly"
    specs=[OverlaySeries("Dry-bulb temperature","dry_bulb_temperature_c","°C","Native"),OverlaySeries("Dew-point temperature","dew_point_temperature_c","°C","Native"),OverlaySeries("Ground temperature 0.20 m","ground_temperature_0_20m_c","°C","Native")]
    cases=[]
    for basis in (CHRONOLOGICAL,INTERANNUAL_OVERLAY):
        df=with_time_basis(frame,basis)
        for loc in SUPPORTED_LOCALES:
            for font in (12,18,26):
                fig,_=build_overlay_figure(df,specs,index[0],index[-1]+pd.offsets.MonthBegin(1),title="Climate time-series overlay")
                before=[(list(t.x),list(t.y)) for t in fig.data]
                overlay_display(fig,{"_ige_i18n_locale":loc})
                fig.update_layout(height=640)
                settings=ChartPresentationSettings(font_size=font)
                apply_chart_presentation(fig,settings)
                apply_explorer_display(fig)
                _space_external_legends(fig,settings,font)
                assert before==[(list(t.x),list(t.y)) for t in fig.data]
                name=f"{basis}-{loc}-{font}.html"
                with responsive_external_labels(fig,settings):
                    fig.write_html(out/name,include_plotlyjs="directory",config={"responsive":True},default_width="100%")
                assert before==[(list(t.x),list(t.y)) for t in fig.data]
                cases.append({"file":name,"basis":basis,"locale":loc,"font":font})
    (out/"cases.json").write_text(json.dumps(cases,indent=2))

if __name__=="__main__":
    main()
