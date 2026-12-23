"""Acceptance checks using newly-generated independent inputs and the supplied survey."""
from pathlib import Path
import sys, tempfile, importlib.util
import numpy as np
import pandas as pd
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src import export, loading, report, statistics, profiling, quality
PAGES=["Dashboard","Data Explorer","Data Cleaning","Exploratory Data Analysis","Visualization","Data Preprocessing","Export & Download"]

def verify(path,sheet=None):
    loaded=loading.load_path(str(path),sheet)
    print(f"\n{path.name}: {len(loaded.df)} rows × {loaded.df.shape[1]} columns",flush=True)
    a=AppTest.from_file(str(ROOT/"app.py"),default_timeout=180).run()
    mime="text/csv" if path.suffix==".csv" else "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    if hasattr(a,"file_uploader"):
        a.file_uploader[0].set_value((path.name,path.read_bytes(),mime)).run()
        if sheet and len(loaded.sheet_names)>1 and a.session_state.active_sheet!=sheet:
            for widget in a.selectbox:
                if widget.label=="Worksheet":
                    widget.set_value(sheet).run()
                    break
    else:
        a.session_state["df"]=loaded.df
        a.session_state["raw_df"]=loaded.df
        a.session_state["dataset_name"]=loaded.name
        a.run()
    assert not a.error and a.session_state["df"].shape==loaded.df.shape
    print("  PASS dataset upload and sheet selection",flush=True)
    for page in PAGES:
        a.radio(key="nav").set_value(page).run()
        if a.error or a.exception:
            raise AssertionError(f"{page}: {[e.value for e in a.error]} {a.exception}")
        print("  PASS "+page,flush=True)
    a.button(key="export-report-html").click().run()
    assert not a.error and a.session_state["report_html"]
    a.button(key="export-bundle").click().run()
    assert not a.error and a.session_state["bundle"]
    a.button(key="export-report-pdf").click().run()
    assert not a.error
    if a.session_state.get("report_pdf"):
        assert a.session_state["report_pdf"].startswith(b"%PDF")
        print("  PASS HTML, PDF and ZIP exports",flush=True)
    else:
        assert a.session_state["report_html"]
        print("  PASS HTML and ZIP; optional PDF falls back to HTML",flush=True)

if __name__=="__main__":
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp); rng=np.random.default_rng(20261221)
        n=125
        warehouse=pd.DataFrame({"Depot":rng.choice(["North","South","East"],n),
                                 "Units":rng.integers(2,100,n).astype(float),
                                 "TransitHours":rng.uniform(1,50,n).round(1),
                                 "Priority":rng.choice(["Regular","Urgent"],n),
                                 "ShipDate":pd.date_range("2026-04-01",periods=n)})
        warehouse.loc[[4,17,42],"Units"]=np.nan
        csv=folder/"fresh-warehouse.csv";csv.write_bytes(export.df_to_csv_bytes(warehouse));verify(csv)
        workbook=folder/"fresh-workbook.xlsx";workbook.write_bytes(export.df_to_excel_bytes({"Notes":pd.DataFrame({"Note":["New test"]}),"Shipments":warehouse}));verify(workbook,"Shipments")
        cats=folder/"fresh-categorical.csv";cats.write_bytes(export.df_to_csv_bytes(pd.DataFrame({"Status":["Open","Closed","Pending"]*4,"Team":["A","B"]*6})));verify(cats)
        if "--survey" in sys.argv:verify(ROOT/"data"/"stack-overflow-survey-2026.xlsx","Student Dataset")
    print("\nAll acceptance checks passed.",flush=True)
