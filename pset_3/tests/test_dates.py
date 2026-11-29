import numpy as np
import pandas as pd
from src.datos import cv_splits, FEATURES

def test_cv_purge():
    dates=pd.date_range("2000-01-01",periods=180,freq="MS")
    df=pd.DataFrame({"observation_date":dates,"label_end":dates+pd.DateOffset(months=15),"target":np.arange(len(dates))%2})
    for tr,va in cv_splits(df):
        assert df.label_end.iloc[tr].max()<df.observation_date.iloc[va].min()

def test_feature_allowlist():
    assert not {"FUT_FECHA","FUT_VALOR_EUR","FECHA_MADUREZ","TARGET_CAIDA30_12M","PLAYER_ID"}.intersection(FEATURES)
