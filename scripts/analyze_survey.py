"""Reproducible case study for the supplied workbook. Not imported by the generic app."""
from pathlib import Path
import sys, json, html
import numpy as np
import pandas as pd
import plotly.express as px
from scipy.stats import spearmanr
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from src import loading, profiling, statistics, charts, cleaning, export

FILE=ROOT/"data"/"stack-overflow-survey-2026.xlsx"
OUT=ROOT/"docs"
raw=loading.load_path(str(FILE),"Student Dataset").df
questions=pd.read_excel(FILE,sheet_name="Analysis Questions")
df=raw.copy()
log=[]
def record(action,before,after,detail=""):
    log.append({"Operation":action,"Before rows":len(before),"After rows":len(after),"Before missing":int(before.isna().sum().sum()),"After missing":int(after.isna().sum().sum()),"Detail":detail})

# Study-specific deduplication rules come from the supplied Preprocessing Notes.
before=df.copy();df=df.drop_duplicates().copy();record("Remove exact duplicates",before,df)
before=df.copy();ids=df.ResponseId.astype("string").str.strip()
base=ids.str.replace(r"_DUP$","",regex=True)
marked=ids.str.endswith("_DUP",na=False)&base.isin(ids[~ids.str.endswith("_DUP",na=False)])
df=df.loc[~marked].copy();record("Remove explicitly marked copies whose base ID exists",before,df,f"{int(marked.sum())} marked copies")
before=df.copy();df["_source_id"]=df.ResponseId.astype("string").str.strip();df["_completeness"]=df.notna().sum(axis=1)
df=df.sort_values("_completeness",ascending=False,kind="stable").drop_duplicates("_source_id",keep="first").sort_index().drop(columns=["_source_id","_completeness"])
record("Resolve remaining repeated respondent IDs",before,df,"Retain most complete response; original order breaks ties. See workbook notes.")
# Standardize text only, choosing most common original spelling as canonical.
before=df.copy()
text_cols=[c for c in df if c not in ["ResponseId","WorkExp","YearsCode","JobSat","Compensation","ConvertedCompYearly"]]
tokens={"unknown","not specified","n/a","na","null",""}
for c in text_cols:
    s=df[c].astype("string").str.strip().str.replace(r"\s+"," ",regex=True)
    s=s.mask(s.str.casefold().isin(tokens))
    if c in ["LanguagesHaveWorkedWith","LanguagesWantToWorkWith","DatabasesHaveWorkedWith","CloudPlatHaveWorkedWith","WebFrameworkHaveWorkedWith","DevIDEHaveWorkedWith","AISelect","AIWorkCurrentlyUse"]:
        s=s.map(lambda val:";".join(dict.fromkeys(x.strip() for x in val.split(";") if x.strip())) if pd.notna(val) else pd.NA).astype("string")
    counts=s.dropna().value_counts()
    canonical={}
    for val in counts.index:canonical.setdefault(val.casefold(),val)
    df[c]=s.map(lambda val:canonical.get(val.casefold(),val) if pd.notna(val) else pd.NA).astype("string")
record("Trim text, normalize case, mark clear placeholders",before,df,"Keep substantive responses such as Prefer not to say and I do not use AI tools.")
# Validation rules are transparent study assumptions, not universal thresholds.
valid_ages={"Under 18 years old","18-24 years old","25-34 years old","35-44 years old","45-54 years old","55-64 years old","65 years or older","Prefer not to say"}
before=df.copy();age=df.Age.copy()
def age_group(v):
    if pd.isna(v):return pd.NA
    if v in valid_ages:return v
    try:n=int(str(v))
    except ValueError:return pd.NA
    if n<13 or n>100:return pd.NA
    if n<18:return "Under 18 years old"
    if n>=65:return "65 years or older"
    for lo,hi in [(18,24),(25,34),(35,44),(45,54),(55,64)]:
        if lo<=n<=hi:return f"{lo}-{hi} years old"
    return pd.NA
df["Age"]=age.map(age_group).astype("string")
validation_rows=[{"Column":"Age","Non-null before":int(age.notna().sum()),"Marked missing":int((age.notna()&df.Age.isna()).sum()),"Rule":"Known age bands; map numeric 13–100 to bands; other values missing"}]
for c,low,high in [("WorkExp",0,70),("YearsCode",0,80),("JobSat",0,10),("ConvertedCompYearly",1,10_000_000),("Compensation",0,None)]:
    s=df[c];n=profiling.to_numeric(s)[0]
    valid=n.ge(low)
    if high is not None:valid&=n.le(high)
    result=n.where(valid)
    validation_rows.append({"Column":c,"Non-null before":int(s.notna().sum()),"Marked missing":int((s.notna()&result.isna()).sum()),"Rule":f"{low} to {high:,}" if high is not None else f"≥ {low}"})
    df[c]=result
record("Convert numerical columns and validate study ranges",before,df,"No blanket IQR removal or imputation. Nonresponses remain missing; use available-case denominators.")
df=df.reset_index(drop=True)
OUT.mkdir(exist_ok=True)
(OUT/"survey-cleaned.csv").write_bytes(export.df_to_csv_bytes(df))
(OUT/"survey-cleaning-log.csv").write_bytes(export.df_to_csv_bytes(pd.DataFrame(log)))
parts=[];md=[];figures=[]
def intro(text):
    parts.append("<p>"+html.escape(text)+"</p>");md.append(text+"\n")
def heading(text):
    parts.append("<h2>"+html.escape(text)+"</h2>");md.append("## "+text+"\n")
def table(t,limit=None):
    if limit is not None:t=t.head(limit)
    t=t.copy()
    for c in t:
        if pd.api.types.is_float_dtype(t[c]):t[c]=t[c].round(3)
    parts.append(t.to_html(index=False,escape=True,na_rep="—"))
    cols=[str(c) for c in t.columns]
    def txt(v):return ("—" if pd.isna(v) else str(v)).replace("|","\\|").replace("\n"," ")
    md.extend(["| "+" | ".join(cols)+" |","| "+" | ".join(["---"]*len(cols))+" |"]+["| "+" | ".join(txt(v) for v in row)+" |" for row in t.itertuples(index=False,name=None)]+[""])
def plot(fig):
    figures.append(fig)
    parts.append(fig.to_html(full_html=False,include_plotlyjs=True if len(figures)==1 else False))
def question(n):
    q=questions.iloc[n-1]["Business / Analytical Question"];heading(f"Q{n}. {q}")
def freq(c,split=False,top=8):
    t = (statistics.multivalue_table(df,c) if split else statistics.frequency_table(df[c])).head(top)
    t = t[["Value","Count","Percent of responses" if split else "Percent"]].rename(columns={"Percent of responses" if split else "Percent":"% of non-missing responses"})
    intro(f"{c}: {df[c].notna().sum():,} valid responses. Percentages use non-missing respondents in this column"+("; respondents may select multiple options." if split else "."))
    table(t)
    plot(charts.values_bar(t.set_index("Value")["Count"], title=f"{c} — most common responses", category_label=c, value_label="Respondents"))
    return t
def group_stat(group,value,top=12):
    t=df[[group,value]].dropna().groupby(group,observed=True)[value].agg(n="count",mean="mean",median="median").reset_index()
    t=t[t.n>=20].sort_values("n",ascending=False).head(top)
    intro(f"{value} by {group}; complete cases, groups of at least 20, top {top} by sample size. Descriptive comparisons are not causal.")
    table(t)
    if not t.empty:plot(px.bar(t,x=group,y="median",hover_data=["n","mean"],title=f"Median {value} by {group}",template="plotly_white"))
def rel(a,b):
    r=statistics.relationship_summary(df[[a,b]].dropna(),a,b)
    if "summary" in r: intro(r["summary"])
    table(pd.DataFrame([{"Measure":k,"Result":str(round(v,4)) if isinstance(v,float) else str(v)} for k,v in r.items() if k in ("test","n","pearson_r","pearson_p","spearman_r","spearman_p","f_stat","p_value","eta_squared","chi2","dof","cramers_v","expected_below_5_pct")]))
intro("Data source: supplied Stack Overflow Developer Survey 2026 workbook, Student Dataset sheet. This is an instructional dataset with deliberately injected data-quality issues; it is not a representative population estimate. Analysis is based on observed valid answers, not imputed survey responses.")
heading("Cleaning and analysis method")
table(pd.DataFrame(log));table(pd.DataFrame(validation_rows))
intro("Salary screening (USD converted compensation) uses a declared 1 to 10,000,000 range to exclude injected extremes. The threshold is an analysis assumption, not a universal salary rule. Missing cells are deliberately retained. The generic DataLens Streamlit app does not depend on the study-specific column names in this standalone script.")
question(1);intro(f"After upload: {len(raw):,} responses and {raw.shape[1]} columns. After deduplication/validation: {len(df):,} responses and {df.shape[1]} columns.")
question(2);p=cleaning.missing_summary(raw)[["Column","Missing","Missing %"]].sort_values("Missing %",ascending=False);p["Cleaned missing"]=p.Column.map(df.isna().sum());table(p)
question(3);intro(f"Raw exact duplicate records: {int(raw.duplicated().sum()):,}. Raw repeated ResponseId values: {int(raw.ResponseId.duplicated().sum()):,}. The workbook also marks {int(raw.ResponseId.astype(str).str.endswith('_DUP').sum())} copied IDs. Cleaning resolves marked and remaining repeated respondent IDs; cleaned exact duplicates: {int(df.duplicated().sum())}.");table(pd.DataFrame(log[:3]))
question(4);q=cleaning.whitespace_report(raw);table(q)
question(5);table(pd.DataFrame(validation_rows))
intro("Examples explicitly documented in Preprocessing Notes include Age -3/150/999, WorkExp -4/120/999, and ConvertedCompYearly -5000/888888888/999999999. We mark implausible values missing rather than automatically treating all IQR outliers as errors.")
question(6);age_t=freq("Age");country_t=freq("Country")
question(7);freq("Education");freq("Employment")
question(8);freq("Role");freq("Industry")
question(9);table(statistics.descriptive_table(df[["WorkExp","YearsCode"]]));plot(charts.histogram(df,"WorkExp"));plot(charts.histogram(df,"YearsCode"));rel("WorkExp","YearsCode")
question(10);freq("OrgSize")
question(11);freq("JobSat",top=11);table(statistics.descriptive_table(df[["JobSat"]]))
question(12);pay=df.ConvertedCompYearly.dropna();intro(f"Based on {len(pay):,} observed, screened converted USD compensation values, median annual compensation is USD {pay.median():,.0f} and mean is USD {pay.mean():,.0f}. Missing and invalid responses are excluded.");table(statistics.descriptive_table(df[["ConvertedCompYearly"]]))
question(13);group_stat("Country","ConvertedCompYearly");group_stat("Role","ConvertedCompYearly");rel("WorkExp","ConvertedCompYearly");plot(charts.scatter(df,"WorkExp","ConvertedCompYearly"))
question(14);lang_t=freq("LanguagesHaveWorkedWith",True,10);freq("LanguagesWantToWorkWith",True,10)
question(15)
for c in ["DatabasesHaveWorkedWith","CloudPlatHaveWorkedWith","WebFrameworkHaveWorkedWith","DevIDEHaveWorkedWith"]:freq(c,True,10)
question(16);freq("AISelect",True)
question(17);freq("AIDaily")
question(18);freq("AISentiment");trust_t=freq("AITrust")
question(19);freq("AIWorkCurrentlyUse",True,10)
question(20);rel("JobSat","WorkExp");group_stat("Employment","JobSat");group_stat("Country","JobSat");rel("JobSat","Employment");rel("JobSat","Country")
question(21)
for group in ["Employment","Role"]:
    for c in ["AITrust","AISentiment"]:
        pair=df[[group,c]].dropna()
        sizes=pair[group].value_counts()
        chosen=sizes[sizes>=20].head(8).index
        pair=pair[pair[group].isin(chosen)]
        counts=pd.crosstab(pair[group],pair[c],normalize="index")*100
        intro(f"{c} by {group}: within-group percentages, complete-case groups n≥20, eight largest groups at most.")
        table(counts.reset_index());rel(group,c)
question(22)
for label,t in [("Largest age group",age_t),("Most commonly used language",lang_t),("Most common AI trust response",trust_t)]:
    top=t.iloc[0];intro(f"{label}: {top['Value']} — {int(top['Count']):,} respondents ({top['% of non-missing responses']:.1f}% of valid answers for that question).")
intro("These are observed associations and sample-specific distributions. Selection bias, missingness and deliberate instructional anomalies limit generalization.")
report="<html><head><meta charset='utf-8'><title>Survey analysis</title><style>body{font:15px/1.6 Arial;max-width:1250px;margin:32px auto;padding:16px;color:#152b2a}h1,h2{color:#047857}h2{margin-top:40px;border-bottom:1px solid #dbe6e1;padding-bottom:10px}table{border-collapse:collapse;margin-bottom:20px;font-size:13px;width:100%}th,td{border:1px solid #dbe6e1;padding:8px;text-align:left;vertical-align:top}th{background:#e8f0ee}.plotly-graph-div{max-width:100%}</style></head><body><h1>Stack Overflow Developer Survey 2026 — 22 analysis questions</h1>"+"".join(parts)+"</body></html>"
(OUT/"survey-analysis.html").write_text(report,encoding="utf-8")
(OUT/"survey-analysis.md").write_text("# Stack Overflow Developer Survey 2026 – 22 analysis questions\n\n"+"\n".join(md),encoding="utf-8")
summary={"raw_rows":len(raw),"cleaned_rows":len(df),"columns":df.shape[1],"raw_missing":int(raw.isna().sum().sum()),"cleaned_missing":int(df.isna().sum().sum()),"raw_duplicates":int(raw.duplicated().sum()),"cleaned_duplicates":int(df.duplicated().sum()),"salary_n":len(pay),"median_salary":float(pay.median()),"mean_salary":float(pay.mean()),"top_age":age_t.iloc[0].to_dict(),"top_language":lang_t.iloc[0].to_dict(),"top_trust":trust_t.iloc[0].to_dict()}
(OUT/"survey-summary.json").write_text(json.dumps(summary,indent=2,ensure_ascii=False,default=str))
print(json.dumps(summary,indent=2,ensure_ascii=False,default=str))
