import os, json, hashlib
from pathlib import Path
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from sklearn.model_selection import TimeSeriesSplit

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "cache"
DOCS = ROOT / "docs"
load_dotenv(ROOT / ".env")
SEED = 42
EXPERIMENT = "elt_soccer_value_csv30"
REGISTRY = "elt_soccer_value-modelo"
THRESHOLD = 0.30
TOLERANCE = 90
COST_FN = float(os.getenv("COST_FN", "2"))
COST_FP = float(os.getenv("COST_FP", "1"))
# Conservative allowlist: no identifiers, future columns, snapshot contract,
# contemporaneous club/league aggregate statistics or mutable dimensions.
BASE_NUM = ["EDAD", "EDAD_CUADRADA", "LOG_MARKET_VALUE_IN_EUR",
            "DRAWDOWN", "MESES_DESDE_PICO", "LOG_RET_6M", "LOG_RET_12M",
            "LOG_RET_ULTIMA", "N_VALORACIONES_HIST", "ANIOS_EN_SERIE",
            "MINUTOS_180D", "MINUTOS_180D_ANTERIORES",
            "PARTIDOS_REGISTRADOS_180D", "PARTIDOS_REGISTRADOS_365D",
            "TIENE_PARTIDOS_180D", "TIENE_PARTIDOS_365D",
            "GOLES_180D", "GOLES_365D"]
DERIVED = ["MINUTOS_POR_PARTIDO_180D", "CAMBIO_MINUTOS_180D"]
NUM = BASE_NUM + DERIVED
CAT = ["COMPETITION_ID"]
FEATURES = NUM + CAT
TARGET = "TARGET_CAIDA30_12M"
META_COLS = ["PLAYER_ID","VALUATION_DATE","FECHA_MADUREZ","FUT_FECHA",
             "FUT_VALOR_EUR","FUT_DESV_DIAS","ESTADO_ETIQUETA",
             "MARKET_VALUE_IN_EUR",TARGET]

def file_hash(path):
    with open(path,"rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()

def source_path():
    return (ROOT / os.getenv("DATASET_PATH","data/08_dataset_modelo.csv")).resolve()

def build_dataset(raw, cutoff):
    df=raw.loc[raw.ESTADO_ETIQUETA.eq("etiquetada")].copy()
    df["observation_date"]=pd.to_datetime(df.VALUATION_DATE)
    df["label_end"]=pd.to_datetime(df.FECHA_MADUREZ)
    df["label_value_date"]=pd.to_datetime(df.FUT_FECHA)
    df=df.loc[df.label_end.le(pd.Timestamp(cutoff))].copy()
    if not df[TARGET].isin([0,1]).all():
        raise ValueError("Invalid mature labels")
    if not df.MARKET_VALUE_IN_EUR.gt(0).all():
        raise ValueError("Nonpositive current value")
    if not (df.label_value_date.gt(df.observation_date)&df.label_value_date.le(df.label_end)).all():
        raise ValueError("Invalid label timing")
    if not df.FUT_DESV_DIAS.abs().le(TOLERANCE).all():
        raise ValueError("Future valuation outside tolerance")
    if not ((df.FUT_VALOR_EUR<=0.7*df.MARKET_VALUE_IN_EUR).astype(int)==df[TARGET]).all():
        raise ValueError("Target mismatch")
    if df.duplicated(["PLAYER_ID","observation_date"]).any():
        raise ValueError("Duplicate player-date")
    df["target"]=df[TARGET].astype(int)
    df["MINUTOS_POR_PARTIDO_180D"]=df.MINUTOS_180D/df.PARTIDOS_REGISTRADOS_180D.replace(0,np.nan)
    df["CAMBIO_MINUTOS_180D"]=df.MINUTOS_180D-df.MINUTOS_180D_ANTERIORES
    for col in NUM:
        df[col]=pd.to_numeric(df[col],errors="raise").replace([np.inf,-np.inf],np.nan)
    for col in CAT:
        df[col]=df[col].astype(object).where(df[col].notna(),np.nan)
    return df[["PLAYER_ID","observation_date","label_end","label_value_date","target"]+FEATURES].sort_values(["observation_date","PLAYER_ID"]).reset_index(drop=True)

def prepare():
    CACHE.mkdir(exist_ok=True); DOCS.mkdir(exist_ok=True)
    path=source_path()
    cutoff=os.getenv("SNAPSHOT_CUTOFF","2026-06-12")
    digest=file_hash(path)
    manifest=CACHE/"manifest.json"
    if manifest.exists():
        return load_split()
    raw=pd.read_csv(path,low_memory=False)
    raw_profile=pd.DataFrame({"column":raw.columns,"dtype":raw.dtypes.astype(str).values,"missing":raw.isna().sum().values,"missing_pct":100*raw.isna().mean().values})
    raw_profile.to_csv(DOCS/"source_profile.csv",index=False)
    raw.ESTADO_ETIQUETA.value_counts(dropna=False).to_csv(DOCS/"label_status.csv")
    df=build_dataset(raw,cutoff)
    dates=np.sort(df.observation_date.unique())
    cut=pd.Timestamp(dates[int(len(dates)*0.8)])
    train=df[(df.observation_date<cut)&(df.label_end<cut)].reset_index(drop=True)
    test=df[df.observation_date>=cut].reset_index(drop=True)
    if min(len(train),len(test))==0: raise ValueError("Empty split")
    dataset=CACHE/"dataset.parquet"
    df.to_parquet(dataset,index=False)
    meta=dict(table=os.getenv("SNOWFLAKE_DATABASE","FOOTBALL")+".GOLD.OBT_FOOTBALL_EVENTS (upstream; supplied CSV)",cutoff=cutoff,extracted_at="unknown: supplied CSV",dataset_sha256=file_hash(dataset),source_csv_sha256=digest,source_rows=len(raw),mature_rows=len(df),holdout_start=str(cut.date()),threshold=THRESHOLD,tolerance=TOLERANCE,cost_fn=COST_FN,cost_fp=COST_FP,train_rows=len(train),test_rows=len(test),purged_rows=len(df)-len(train)-len(test),features=FEATURES)
    manifest.write_text(json.dumps(meta,indent=2))
    return train,test,meta

def load_split():
    meta=json.loads((CACHE/"manifest.json").read_text())
    if meta["source_csv_sha256"]!=file_hash(source_path()) or meta["cutoff"]!=os.getenv("SNAPSHOT_CUTOFF","2026-06-12") or meta["features"]!=FEATURES or (meta["cost_fn"],meta["cost_fp"])!=(COST_FN,COST_FP):
        raise ValueError("Source/config changed: archive cache and start fresh")
    path=CACHE/"dataset.parquet"
    if file_hash(path)!=meta["dataset_sha256"]: raise ValueError("Dataset changed")
    df=pd.read_parquet(path)
    cut=pd.Timestamp(meta["holdout_start"])
    return df[(df.observation_date<cut)&(df.label_end<cut)].reset_index(drop=True),df[df.observation_date>=cut].reset_index(drop=True),meta

def cv_splits(train,n_splits=4):
    dates=np.sort(train.observation_date.unique())
    folds=[]
    for ti,vi in TimeSeriesSplit(n_splits=n_splits).split(dates):
        start=pd.Timestamp(dates[vi[0]])
        tr=np.flatnonzero(train.observation_date.isin(dates[ti]) & (train.label_end<start))
        va=np.flatnonzero(train.observation_date.isin(dates[vi]))
        if len(tr)==0 or train.target.iloc[tr].nunique()!=2 or train.target.iloc[va].nunique()!=2:
            raise ValueError("Invalid temporal fold")
        folds.append((tr,va))
    return folds
