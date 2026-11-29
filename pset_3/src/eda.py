import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from .datos import DOCS, FEATURES, NUM, prepare

def explore():
    train,_,meta=prepare()
    print(meta)
    print(pd.read_csv(DOCS/"source_profile.csv").to_string(index=False))
    print(pd.read_csv(DOCS/"label_status.csv").to_string(index=False))
    x=train[NUM]
    x.describe().T.to_csv(DOCS/"eda_descriptive.csv")
    q1=x.quantile(.25); q3=x.quantile(.75); iqr=q3-q1
    z=(x-x.mean())/x.std(ddof=0).replace(0,np.nan)
    audit=pd.DataFrame({"missing_pct":100*x.isna().mean(),"iqr_outliers":(x.lt(q1-1.5*iqr)|x.gt(q3+1.5*iqr)).sum(),"z_outliers":z.abs().ge(3).sum()})
    audit.to_csv(DOCS/"eda_quality.csv")
    print(audit)
    corr=train[NUM+["target"]].corr(method="spearman")
    corr.to_csv(DOCS/"eda_correlation.csv")
    fig,ax=plt.subplots(figsize=(6,3)); train.target.value_counts().sort_index().plot.bar(ax=ax); ax.set(xlabel="Target",ylabel="Rows"); fig.tight_layout(); fig.savefig(DOCS/"eda_target.png",dpi=140); plt.show()
    fig,ax=plt.subplots(figsize=(6,3)); ax.hist(train.LOG_MARKET_VALUE_IN_EUR,bins=45); ax.set(xlabel="Log market value"); fig.tight_layout(); fig.savefig(DOCS/"eda_value.png",dpi=140); plt.show()
    fig,axes=plt.subplots(4,5,figsize=(15,10))
    for col,ax in zip(NUM,axes.flat):
        sns.boxplot(y=x[col],ax=ax); ax.set_title(col,fontsize=7); ax.set_ylabel("")
    fig.tight_layout(); fig.savefig(DOCS/"eda_boxplots.png",dpi=140); plt.show()
    fig,ax=plt.subplots(figsize=(13,10)); sns.heatmap(corr,cmap="vlag",center=0,ax=ax); fig.tight_layout(); fig.savefig(DOCS/"eda_corr.png",dpi=140); plt.show()
    findings=pd.DataFrame([
        {"hallazgo":"Desbalance","evidencia":f"Positivos: {train.target.mean():.2%}","consecuencia":"AP y coste de errores."},
        {"hallazgo":"Cobertura deportiva incompleta","evidencia":f"MINUTOS_180D ausente: {audit.loc['MINUTOS_180D','missing_pct']:.2f}%","consecuencia":"No sustituir ausencia por cero; imputar dentro del fold y conservar indicadores de cobertura."},
        {"hallazgo":"Historial de valor","evidencia":f"Spearman LOG_RET_12M: {corr.loc['LOG_RET_12M','target']:.3f}; EDAD: {corr.loc['EDAD','target']:.3f}","consecuencia":"Conservar tendencia y edad; comparar modelos no lineales."}])
    findings.to_csv(DOCS/"eda_findings.csv",index=False)
    return findings
