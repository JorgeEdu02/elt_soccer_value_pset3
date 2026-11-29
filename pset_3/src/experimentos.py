import os, json, subprocess, time
import numpy as np
import pandas as pd
import mlflow
import mlflow.sklearn
from mlflow.models import infer_signature
from sklearn.base import clone
from sklearn.metrics import average_precision_score, brier_score_loss, precision_score, recall_score
from sklearn.model_selection import ParameterSampler
from .datos import ROOT,CACHE,DOCS,FEATURES,SEED,EXPERIMENT,REGISTRY,COST_FN,COST_FP,cv_splits,load_split
from .pipeline import models,make_pipeline,spaces

METRIC='cv_ap_mean'
def setup():
    mlflow.set_tracking_uri(os.getenv('MLFLOW_TRACKING_URI','http://127.0.0.1:5000'))
    return mlflow.set_experiment(EXPERIMENT).experiment_id

def git_commit():
    return subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()

def context(meta,phase,name):
    mlflow.set_tags({'phase':phase,'family':name,'git_commit':git_commit(),'dataset_hash':meta['dataset_sha256']})
    mlflow.log_params({'seed':SEED,'source_table':meta['table'],'snapshot_cutoff':meta['cutoff'],'snapshot_extracted_at':meta['extracted_at'],'dataset_sha256':meta['dataset_sha256'],'source_csv_sha256':meta['source_csv_sha256'],'depreciation_threshold':meta['threshold'],'label_tolerance_days':meta['tolerance'],'cost_fn':COST_FN,'cost_fp':COST_FP,'holdout_start':meta['holdout_start']})

def predict(model,X): return model.predict_proba(X)[:,1]
def cost(y,p,t):
    y=np.asarray(y); flag=np.asarray(p)>=t
    return float((COST_FN*np.sum((y==1)&~flag)+COST_FP*np.sum((y==0)&flag))/len(y))
def threshold_for(y,p):
    grid=np.r_[np.linspace(0,1,101),np.nextafter(1.,2.)]
    return float(min(grid,key=lambda t:(cost(y,p,t),-t)))

def evaluate(model,train,folds):
    X,y=train[FEATURES],train.target
    ap,fit,fold_train=[],[],[]
    oof=np.full(len(train),np.nan)
    for tr,va in folds:
        p=clone(model); t=time.perf_counter(); p.fit(X.iloc[tr],y.iloc[tr]); fit.append(time.perf_counter()-t)
        pred=predict(p,X.iloc[va]); oof[va]=pred
        ap.append(average_precision_score(y.iloc[va],pred))
        fold_train.append(average_precision_score(y.iloc[tr],predict(p,X.iloc[tr])))
    mask=np.isfinite(oof)
    t=threshold_for(y[mask],oof[mask])
    start=time.perf_counter(); model.fit(X,y); elapsed=time.perf_counter()-start
    train_ap=average_precision_score(y,predict(model,X))
    return model,{'train_ap':float(train_ap),'cv_ap_mean':float(np.mean(ap)),'cv_ap_std':float(np.std(ap,ddof=1)), 'cv_train_ap_mean':float(np.mean(fold_train)), 'gap':float(np.mean(fold_train)-np.mean(ap)), 'train_seconds':elapsed,'cv_fit_seconds':float(sum(fit)), 'decision_threshold':t,'oof_cost':cost(y[mask],oof[mask],t),'oof_brier':float(brier_score_loss(y[mask],oof[mask]))},ap

def log_model(model,train):
    sample=train[FEATURES].head(5).copy()
    mlflow.sklearn.log_model(model,artifact_path='pipeline',signature=infer_signature(sample,model.predict(sample)),input_example=sample,code_paths=[str(ROOT/'src')])

def run_one(name,est,train,meta,folds,phase,params=None,nested=False):
    with mlflow.start_run(run_name=name,nested=nested) as run:
        context(meta,phase,name)
        mlflow.log_params({f'model__{k}':str(v) for k,v in est.get_params(deep=False).items()})
        model,metrics,ap=evaluate(make_pipeline(est),train,folds)
        mlflow.log_metrics(metrics)
        mlflow.log_dict({'fold_ap':ap,'selected_params':params or {}},'evaluation.json')
        log_model(model,train)
        return {'name':name,'run_id':run.info.run_id,**metrics,'params':params or {},'learning_rate':str(est.get_params().get('learning_rate_init',est.get_params().get('learning_rate','N/A')))}

def baseline_candidates():
    setup(); train,_,meta=load_split(); folds=cv_splits(train)
    if (CACHE/'candidates.json').exists():
        return pd.DataFrame(json.loads((CACHE/'candidates.json').read_text())).drop(columns='params')
    rows=[]
    for name,est in models().items():
        rows.append(run_one(name,est,train,meta,folds,'baseline' if name in ('dummy','business') else 'candidate'))
    (CACHE/'candidates.json').write_text(json.dumps(rows,indent=2))
    return pd.DataFrame(rows).drop(columns='params')

def tuning():
    setup(); train,_,meta=load_split(); folds=cv_splits(train)
    if (CACHE/'tuning.json').exists():
        return pd.DataFrame(json.loads((CACHE/'tuning.json').read_text())).drop(columns='params')
    candidates=json.loads((CACHE/'candidates.json').read_text())
    top=sorted([r for r in candidates if r['name'] not in ('dummy','business')],key=lambda r:r[METRIC],reverse=True)[:3]
    rows=[]
    for base in top:
        name=base['name']; children=[]
        with mlflow.start_run(run_name=f'{name}_search'):
            context(meta,'tuning_parent',name)
            mlflow.log_params({'n_iter':30,'search':'ParameterSampler','cv_folds':len(folds)})
            for params in ParameterSampler(spaces()[name],n_iter=30,random_state=SEED):
                params={k:(v.item() if isinstance(v,np.generic) else v) for k,v in params.items()}
                # JSON supports tuples as arrays; estimator receives original tuple here.
                children.append(run_one(name,models()[name].set_params(**params),train,meta,folds,'tuning',params,nested=True))
            best=max(children,key=lambda r:r[METRIC]); mlflow.log_metric('best_cv_ap',best[METRIC]); mlflow.set_tag('best_child',best['run_id'])
        rows.extend(children)
    (CACHE/'tuning.json').write_text(json.dumps(rows,indent=2))
    return pd.DataFrame(rows).drop(columns='params')

def select():
    eid=setup(); train,test,meta=load_split()
    baseline=json.loads((CACHE/'candidates.json').read_text()); tuned=json.loads((CACHE/'tuning.json').read_text())
    choices=[]
    for base in baseline:
        if base['name'] in ('dummy','business'): continue
        trials=[r for r in tuned if r['name']==base['name']]
        best=max(trials,key=lambda r:r[METRIC]) if trials else base
        delta=best[METRIC]-base[METRIC]
        chosen=best if delta>max(base['cv_ap_std'],best['cv_ap_std']) else base
        choices.append(chosen)
    choices.sort(key=lambda r:r[METRIC],reverse=True)
    winner,runner=choices[:2]
    # Prefer the simpler family if scores are within fold variability.
    simplicity={'logistic':0,'naive_bayes':1,'boosting':2,'forest':3,'mlp':4}
    if winner[METRIC]-runner[METRIC]<=max(winner['cv_ap_std'],runner['cv_ap_std']) and simplicity[runner['name']]<simplicity[winner['name']]:
        winner,runner=runner,winner
    final_path=CACHE/'final.json'
    if final_path.exists(): raise RuntimeError('Holdout already evaluated. Use verify() instead of rerunning selection.')
    client=mlflow.MlflowClient(); results=[]
    for alias,choice in [('champion',winner),('challenger',runner)]:
        model=mlflow.sklearn.load_model(f"runs:/{choice['run_id']}/pipeline")
        with mlflow.start_run(run_name=alias) as run:
            context(meta,'final',choice['name']); mlflow.set_tag('source_run_id',choice['run_id'])
            mlflow.log_params({'threshold':choice['decision_threshold'],'selected_params':str(choice['params'])})
            t0=time.perf_counter(); p=predict(model,test[FEATURES]); elapsed=time.perf_counter()-t0
            y=test.target; t=choice['decision_threshold']; flag=p>=t
            scores={'test_ap':float(average_precision_score(y,p)),'test_cost':cost(y,p,t),'test_brier':float(brier_score_loss(y,p)),'test_precision':float(precision_score(y,flag,zero_division=0)),'test_recall':float(recall_score(y,flag,zero_division=0)),'inference_seconds':elapsed,'inference_ms_per_row':1000*elapsed/len(y)}
            mlflow.log_metrics({**scores,**{k:choice[k] for k in ['train_ap','cv_ap_mean','cv_ap_std','gap','train_seconds']}})
            log_model(model,train)
            version=mlflow.register_model(f'runs:/{run.info.run_id}/pipeline',REGISTRY)
            client.set_registered_model_alias(REGISTRY,alias,version.version)
            results.append({'alias':alias,'name':choice['name'],'run_id':run.info.run_id,'source_run_id':choice['run_id'],'version':str(version.version),'decision_threshold':t,**scores,**{k:choice[k] for k in ['cv_ap_mean','cv_ap_std','train_seconds']}})
    final_path.write_text(json.dumps(results,indent=2)); DOCS.mkdir(exist_ok=True)
    mlflow.search_runs(experiment_ids=[eid]).to_csv(DOCS/'corridas.csv',index=False)
    return pd.DataFrame(results)

def export_runs():
    eid=setup()
    mlflow.search_runs(experiment_ids=[eid]).to_csv(DOCS/'corridas.csv',index=False)

def verify():
    setup(); _,test,_=load_split(); r=json.loads((CACHE/'final.json').read_text())[0]
    model=mlflow.sklearn.load_model(f'models:/{REGISTRY}@champion')
    pred=predict(model,test[FEATURES]); ap=average_precision_score(test.target,pred)
    logged=mlflow.MlflowClient().get_run(r['run_id']).data.metrics['test_ap']
    assert np.isclose(ap,logged,rtol=0,atol=1e-12),(ap,logged)
    print(f'Champion v{r["version"]}: AP={ap:.12f}; registered={logged:.12f}')
    return ap
