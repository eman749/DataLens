"""Regression coverage for the issues identified during the project review."""
from pathlib import Path
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from src import charts, cleaning, export, report, statistics
ROOT=Path(__file__).resolve().parents[1]

def test_empty_numeric_scope():
    df=pd.DataFrame({"Status":["Open","Closed"]})
    table=statistics.descriptive_table(df,[])
    assert table.empty and "Mean" in table
    assert statistics.correlation_matrix(df,[]).empty
    assert statistics.descriptive_table(df).loc[0,"Mode"]=="Closed"

def test_preaggregated_values():
    df=pd.DataFrame({"group":["A","A","B","B"],"price":[10,20,100,200]})
    results=statistics.groupby_table(df,["group"],["price"],["mean"])
    fig=charts.values_bar(results.set_index("group")["price (mean)"])
    assert dict(zip(fig.data[0].y,fig.data[0].x))=={"A":15.0,"B":150.0}

def test_multiselect_actual_chart_counts():
    df=pd.DataFrame({"language":["Python;SQL","Python;Java","Python;SQL","SQL;SQL"]})
    table=statistics.multivalue_table(df,"language")
    counts=dict(zip(table.Value,table.Count))
    assert counts=={"Python":3,"SQL":3,"Java":1}
    f=charts.frequency_bar(df,"language",delimiter=";")
    assert dict(zip(f.data[0].y,f.data[0].x))==counts
    assert table.loc[table.Value=="Python","Percent of responses"].iloc[0]==75

def test_validation_and_replay():
    df=pd.DataFrame({"age":[25,-3,999,None,38],"country":["Egypt","Egypt","bad","USA",None]})
    out,step=cleaning.validate_column(df,"age",18,100)
    assert out.age.isna().sum()==3 and step.cells_affected==2
    assert cleaning.replay(df,step).equals(out)
    flag,_=cleaning.validate_column(df,"country",allowed=["Egypt","USA"],action="Flag in new column")
    assert flag.country_invalid.tolist()==[False,False,True,False,False]

def test_upload_same_name_and_size_clears_report():
    app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=120).run()
    app.file_uploader[0].set_value(("sample.csv",b"category,number\nA,10\nB,20\n","text/csv")).run()
    assert app.session_state["df"].number.tolist()==[10,20]
    app.radio(key="nav").set_value("Export & Download").run()
    app.button(key="export-report-html").click().run()
    assert app.session_state["report_html"]
    app.file_uploader[0].set_value(("sample.csv",b"category,number\nC,30\nD,40\n","text/csv")).run()
    assert app.session_state["df"].number.tolist()==[30,40]
    assert app.session_state["report_html"] is None and not app.error

def test_category_only_reports_and_bundle():
    app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=120).run()
    app.file_uploader[0].set_value(("category.csv",b"Status,Team\nOpen,A\nClosed,B\nOpen,B\n","text/csv")).run()
    app.radio(key="nav").set_value("Export & Download").run()
    app.button(key="export-report-html").click().run()
    assert not app.error and "Descriptive statistics" in app.session_state["report_html"]
    app.button(key="export-bundle").click().run()
    assert not app.error and app.session_state["bundle"]

def test_search_propagates_and_handles_literal_symbols():
    app=AppTest.from_file(str(ROOT/"app.py"),default_timeout=120).run()
    app.file_uploader[0].set_value(("category.csv",b"Status,Team\nOpen [1],A\nClosed,B\nOpen,B\n","text/csv")).run()
    app.radio(key="nav").set_value("Data Explorer").run()
    app.text_input(key="explorer-search").set_value("[").run()
    assert len(app.session_state["filtered_df"])==1 and not app.error
