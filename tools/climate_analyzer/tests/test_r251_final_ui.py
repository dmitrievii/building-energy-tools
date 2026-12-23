import pandas as pd
from streamlit.testing.v1 import AppTest
from bioclimatic.ui import COLUMNS

def test_strategy_field_view():
    app=AppTest.from_string("""
import pandas as pd
from bioclimatic.ui import render_fields,COLUMNS
idx=pd.date_range('2025-01-01',periods=72,freq='h')
df=pd.DataFrame([[22.,8.,300.,400.,3.]]*72,index=idx,columns=COLUMNS)
render_fields(df,df.iloc[24:],101325.,'en')
""").run()
    assert not app.exception
    for view in ('grid','contour','points'):
        app.radio(key='r251_view').set_value(view).run()
        assert not app.exception
    app.selectbox(key='r251_strategy').set_value(15).run()
    app.radio(key='r251_mode').set_value('residual').run()
    assert not app.exception
    app.checkbox(key='r251_overlay').check().run()
    assert not app.exception
    app.button(key='r251_reset').click().run()
    assert not app.exception
