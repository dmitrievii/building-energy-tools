"""Verify downloaded CSVs against English values and exact locale schema labels."""
import csv,json
from pathlib import Path
from epw_climate_analyzer.i18n.overview import label,local_value,note
from epw_climate_analyzer.i18n.explorer import calendar_label
root=Path("artifacts/r227-q")
files=sorted((root/"en").glob("*.csv"))
assert len(files)==10,files
def read(p):
    with p.open(encoding="utf-8-sig",newline="") as f:return list(csv.reader(f))
rows=[]
for locale in ("en","de","es","ru"):
    for file in files:
        a,b=read(file),read(root/locale/file.name)
        assert len(a)==len(b) and all(len(x)==len(y) for x,y in zip(a,b))
        assert b[0]==[label(x,locale) for x in a[0]],(file,locale,b[0])
        for x,y in zip(a[1:],b[1:]):
            if a[0]==["Metric","Value","Unit","Interpretation"]:
                expected=[label(x[0],locale),local_value(x[1],locale),label(x[2],locale),note(x[3],locale)]
            elif a[0][0] in ("Month","Season"):
                expected=[calendar_label(x[0],locale),*x[1:]]
            else:expected=x
            assert y==expected,(locale,file.name,x,y,expected)
        rows.append({"locale":locale,"file":file.name,"rows":len(a)-1,"status":"PASS"})
# Cross-check browser trace against the selected canonical CSV column.
browser=json.loads((root/"browser.json").read_text())
for width in (1280,390):
    for idx,filename in ((7,"epw_monthly_summary.csv"),(8,"epw_seasonal_summary.csv")):
        table=read(root/"en"/filename)
        column=table[0].index("Mean dry-bulb [°C]")
        expected=[float(row[column]) if row[column] else None for row in table[1:]]
        assert browser["charts"][f"{width}-{idx}"]["y"]==expected,(width,filename)
(root/"csv-evidence.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2))
print(f"PASS {len(rows)} downloaded CSVs")
