import numpy as np
import pandas as pd
from .datos import FEATURES, NUM, CAT, DOCS, load_split, cv_splits

def evidence():
    train,_,_=load_split()
    assert (train.label_value_date>train.observation_date).all()
    assert (train.label_value_date<=train.label_end).all()
    assert not set(["FUT_FECHA","FUT_VALOR_EUR","FUT_DESV_DIAS","FECHA_MADUREZ","TARGET_CAIDA30_12M","PLAYER_ID"]).intersection(FEATURES)
    for tr,va in cv_splits(train):
        assert train.label_end.iloc[tr].max()<train.observation_date.iloc[va].min()
    rows=[]
    for name,definition in [
        ("MINUTOS_POR_PARTIDO_180D","MINUTOS_180D / PARTIDOS_REGISTRADOS_180D; unknown if zero matches"),
        ("CAMBIO_MINUTOS_180D","MINUTOS_180D - MINUTOS_180D_ANTERIORES; unknown if either absent")]:
        rows.append(dict(feature=name,definition=definition,spearman=train[[name,"target"]].corr(method="spearman").iloc[0,1],missing_pct=100*train[name].isna().mean(),availability="Historical windows in supplied CSV; upstream window code must be audited",encoding="Numeric; median imputation and scaling inside folds"))
    result=pd.DataFrame(rows)
    result.to_csv(DOCS/"feature_evidence.csv",index=False)
    return result
