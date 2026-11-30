"""Supplementary audit of frozen PSet 3 models. No estimator fit or tracking writes."""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import mlflow
import mlflow.sklearn
from sklearn.metrics import average_precision_score, roc_auc_score, precision_score, recall_score
from sklearn.inspection import permutation_importance

ROOT = Path.cwd()
if not (ROOT / 'src' / 'datos.py').is_file():
    raise SystemExit('Run from the pset_3 directory')
sys.path.insert(0, str(ROOT))
from src.datos import FEATURES, CACHE, REGISTRY, source_path, file_hash, load_split, cv_splits
from src.experimentos import setup

EXPECTED_HASH = '6194c733714b67272391f60b03bbaea19dbc6f1b65299cdccdac9e853e15ebd0'
UPSTREAM = 'https://github.com/iCebka/pset-3-test/tree/0d9fa5227e2e3a4ad26bb392636c2cd2b2da07e4'
EXPECTED_RUNS = {'champion': 'ddab612eec3843a3a8dabf1a98ad126d'}


def rule(x):
    a = x['MINUTOS_180D'].to_numpy(float)
    b = x['MINUTOS_180D_ANTERIORES'].to_numpy(float)
    known = np.isfinite(a) & np.isfinite(b) & (b > 0)
    return ((x['EDAD'].to_numpy(float) > 30) | (known & (3*a < 2*b))).astype(int)


def group_scores(train, evaluation):
    # Empirical calibration of a fixed rule, not refitting a candidate model.
    a, y = rule(train), train.target.to_numpy()
    p = np.array([y[a == i].mean() if (a == i).any() else y.mean() for i in (0, 1)])
    return p[rule(evaluation)]


def classification(y, scores):
    return dict(roc_auc=float(roc_auc_score(y, scores)), ap=float(average_precision_score(y, scores)))


def top_k(scores, k):
    # Input rows are already sorted by date and player ID in load_split().
    order = np.argsort(-np.asarray(scores), kind='stable')
    a = np.zeros(len(scores), dtype=int)
    a[order[:k]] = 1
    return a


def economics(y, alert, current, future):
    y, alert = np.asarray(y), np.asarray(alert)
    loss = np.maximum(0, current-future)*(y == 1)
    total = float(loss.sum())
    missed = float(loss[alert == 0].sum())
    return dict(alerts=int(alert.sum()), alert_rate=float(alert.mean()),
                precision=float(precision_score(y, alert, zero_division=0)),
                recall=float(recall_score(y, alert, zero_division=0)),
                loss_total_eur=total, loss_not_alerted_eur=missed,
                monetary_coverage=1-missed/total if total else np.nan)


def main():
    if file_hash(source_path()) != EXPECTED_HASH:
        raise ValueError('Unexpected source CSV hash; stop audit')
    train, test, meta = load_split()
    if (len(train), len(test), meta['holdout_start']) != (244069, 186067, '2020-12-28'):
        raise ValueError('Unexpected original split')
    # Fixed rule evaluated in the original CV folds, without any candidate fit.
    rows = []
    for i, (tr, va) in enumerate(cv_splits(train), 1):
        a, b = train.iloc[tr], train.iloc[va]
        scores = group_scores(a, b)
        alerts = rule(b)
        rows.append(dict(fold=i, train_rows=len(a), val_rows=len(b),
                         **classification(b.target, scores),
                         precision=precision_score(b.target, alerts, zero_division=0),
                         recall=recall_score(b.target, alerts, zero_division=0),
                         alert_rate=alerts.mean()))
    cv = pd.DataFrame(rows)
    # Supplemental analysis of the already evaluated holdout. No new selection.
    raw = pd.read_csv(source_path(), usecols=['PLAYER_ID','VALUATION_DATE','MARKET_VALUE_IN_EUR','FUT_VALOR_EUR'], low_memory=False)
    raw['observation_date'] = pd.to_datetime(raw.pop('VALUATION_DATE'))
    amounts = test[['PLAYER_ID','observation_date']].merge(raw, on=['PLAYER_ID','observation_date'], how='left', validate='one_to_one', sort=False)
    assert amounts[['PLAYER_ID','observation_date']].equals(test[['PLAYER_ID','observation_date']].reset_index(drop=True))
    current, future = amounts.MARKET_VALUE_IN_EUR.to_numpy(float), amounts.FUT_VALOR_EUR.to_numpy(float)
    y = test.target.to_numpy()
    if not np.isfinite(current).all() or not np.isfinite(future).all():
        raise ValueError('Missing monetary values in holdout')
    assert np.array_equal((future <= .7*current).astype(int), y)
    mlflow.set_tracking_uri('http://127.0.0.1:5000')
    client = mlflow.MlflowClient()
    final = json.loads((CACHE / 'final.json').read_text())
    scores = {'baseline_pset1': group_scores(train, test)}
    fixed = {'baseline_pset1': rule(test)}
    models = {}
    for entry in final:
        alias = entry['alias']
        version = client.get_model_version_by_alias(REGISTRY, alias)
        if str(version.version) != str(entry['version']) or version.run_id != entry['run_id']:
            raise ValueError(f'Alias {alias} changed; stop audit')
        if alias in EXPECTED_RUNS and version.run_id != EXPECTED_RUNS[alias]:
            raise ValueError('Unexpected original champion')
        model = mlflow.sklearn.load_model(f'models:/{REGISTRY}/{version.version}')
        p = model.predict_proba(test[FEATURES])[:, 1]
        recorded = client.get_run(entry['run_id']).data.metrics['test_ap']
        if not np.isclose(average_precision_score(y,p), recorded, rtol=0, atol=1e-12):
            raise ValueError(f'Original AP mismatch for {alias}')
        scores[alias] = p
        fixed[alias] = (p >= entry['decision_threshold']).astype(int)
        models[alias] = model
    k = int(fixed['baseline_pset1'].sum())
    results = []
    for name, p in scores.items():
        for policy, a in [('original_rule_or_threshold',fixed[name]), ('same_alert_budget_as_baseline',top_k(p,k))]:
            results.append(dict(model=name, policy=policy, **classification(y,p), **economics(y,a,current,future)))
        for pct in (.10,.20,.30):
            a = top_k(p, int(np.floor(len(y)*pct)))
            results.append(dict(model=name, policy=f'top_{int(pct*100)}pct', **classification(y,p), **economics(y,a,current,future)))
    result = pd.DataFrame(results)
    # Descriptive importance on training only, not an independent validation score.
    sample = train.sample(n=min(3000,len(train)),random_state=42)
    importance = permutation_importance(models['champion'], sample[FEATURES], sample.target,
                                        scoring='average_precision', n_repeats=3, random_state=42, n_jobs=1)
    imp = pd.DataFrame(dict(feature=FEATURES, ap_drop_mean=importance.importances_mean,
                            ap_drop_std=importance.importances_std)).sort_values('ap_drop_mean',ascending=False)
    out = ROOT / 'docs' / 'integracion'
    out.mkdir(parents=True,exist_ok=True)
    cv.to_csv(out/'baseline_pset1_cv.csv',index=False)
    result.to_csv(out/'metricas_complementarias_holdout.csv',index=False)
    imp.to_csv(out/'permutation_importance_train.csv',index=False)
    (out/'audit_manifest.json').write_text(json.dumps(dict(upstream=UPSTREAM,source_csv_sha256=EXPECTED_HASH,
        holdout_start=meta['holdout_start'],holdout_rows=len(test),train_rows=len(train),
        model_runs={e['alias']:e['run_id'] for e in final},
        interpretation='Post hoc metrics on previously evaluated holdout; no model or threshold selection. Importance on training only.',
        upstream_selection_cutoff='2023-07-01',
        caveat='Upstream feature selection used development data overlapping this holdout and CV; independence not established.',
        tie_break='Stable date/player ordering; no labels used', importance_sample=len(sample), importance_repeats=3),indent=2))
    print('\nBASELINE ORIGINAL - CV')
    print(cv.to_string(index=False))
    print(cv[['roc_auc','ap']].agg(['mean','std']).to_string())
    print('\nMETRICAS COMPLEMENTARIAS - HOLDOUT YA EVALUADO')
    print(result[['model','policy','roc_auc','ap','alerts','monetary_coverage','loss_not_alerted_eur']].to_string(index=False))
    print('\nIMPORTANCIA DESCRIPTIVA - TRAIN')
    print(imp.head(10).to_string(index=False))
    print('\nAUDIT OK - No candidate retraining, no new MLflow runs, no registry changes.')


if __name__ == '__main__':
    main()
