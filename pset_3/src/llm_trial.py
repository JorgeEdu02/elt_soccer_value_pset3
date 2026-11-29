import json
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score
from .datos import CACHE,DOCS,FEATURES,SEED,load_split,cv_splits

def export_prompt():
    train,_,_=load_split()
    _,va=cv_splits(train)[-1]
    sample=train.iloc[va].sample(n=min(30,len(va)),random_state=SEED)
    x=sample[FEATURES].copy().reset_index(drop=True)
    x.insert(0,'case_id',np.arange(len(x)))
    rows=json.loads(x.to_json(orient='records'))
    instruction='Estimate the probability of a market value decline of at least '+str(100*float(json.loads((CACHE/'manifest.json').read_text())['threshold']))+' percent in the next 12 months. Use only the supplied historical features. Return a JSON array of objects with case_id and probability (0 to 1). Do not identify players or use external data. Missing fields are unknown.\n'
    (DOCS/'llm_prompt.txt').write_text(instruction+json.dumps(rows,indent=2))
    pd.DataFrame({'case_id':x.case_id,'target':sample.target.to_numpy()}).to_csv(CACHE/'llm_labels.csv',index=False)
    print('Prompt exported. Submit it to a chosen LLM; save its raw JSON response in docs/llm_response.json. Do not give it the labels.')

def evaluate_response():
    path=DOCS/'llm_response.json'
    if not path.exists():
        print('LLM trial pending: no real response supplied.'); return
    from .experimentos import setup,context
    import mlflow
    _,_,meta=load_split(); setup()
    pred=pd.read_json(path); labels=pd.read_csv(CACHE/'llm_labels.csv')
    if pred.case_id.duplicated().any() or set(pred.case_id)!=set(labels.case_id) or not pred.probability.between(0,1).all(): raise ValueError('Invalid LLM response')
    df=labels.merge(pred,on='case_id',validate='one_to_one'); score=average_precision_score(df.target,df.probability)
    model_info=DOCS/'llm_model.txt'
    if not model_info.exists() or not model_info.read_text().strip(): raise ValueError('Record exact LLM model and date in docs/llm_model.txt')
    with mlflow.start_run(run_name='llm_prompt_trial'):
        context(meta,'llm_trial','llm'); mlflow.log_param('llm_model',model_info.read_text().strip()); mlflow.log_metric('sample_ap',score)
        for f in ['llm_prompt.txt','llm_response.json','llm_model.txt']: mlflow.log_artifact(str(DOCS/f))
    print('LLM sample AP:',score,'Not directly comparable to full CV.')
