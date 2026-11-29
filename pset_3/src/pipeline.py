import numpy as np
from sklearn.base import BaseEstimator, ClassifierMixin
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier, HistGradientBoostingClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.naive_bayes import GaussianNB
from scipy.stats import loguniform, randint, uniform
from .datos import NUM,CAT,SEED,THRESHOLD

class BusinessRule(ClassifierMixin, BaseEstimator):
    def __init__(self, threshold=THRESHOLD): self.threshold=threshold
    def fit(self,X,y):
        self.classes_=np.array([0,1]); self.prior_=float(np.mean(y)); return self
    def predict_proba(self,X):
        a=np.asarray(X['LOG_RET_12M'],dtype=float)
        p=np.where(np.isfinite(a),(a<=np.log1p(-self.threshold)).astype(float),self.prior_)
        return np.column_stack([1-p,p])
    def predict(self,X): return (self.predict_proba(X)[:,1]>=.5).astype(int)

def models():
    return {'dummy':DummyClassifier(strategy='prior'), 'business':BusinessRule(), 'logistic':LogisticRegression(random_state=SEED), 'forest':RandomForestClassifier(random_state=SEED,n_jobs=-1), 'boosting':HistGradientBoostingClassifier(random_state=SEED), 'mlp':MLPClassifier(random_state=SEED), 'naive_bayes':GaussianNB()}

def make_pipeline(model):
    if isinstance(model,BusinessRule):
        # Keep raw percentage and missingness for the explicit business heuristic.
        return Pipeline([('model',model)])
    numeric=Pipeline([('impute',SimpleImputer(strategy='median',keep_empty_features=True)),('scale',StandardScaler())])
    categorical=Pipeline([('impute',SimpleImputer(strategy='constant',fill_value='missing',keep_empty_features=True)),('encode',OneHotEncoder(handle_unknown='ignore',sparse_output=False,max_categories=16))])
    return Pipeline([('prepare',ColumnTransformer([('num',numeric,NUM),('cat',categorical,CAT)])),('model',model)])

def spaces():
    return {'logistic':{'C':loguniform(1e-4,1e3),'class_weight':[None,'balanced'],'max_iter':[300,600]},
            'forest':{'n_estimators':randint(60,220),'max_depth':[5,10,20,None],'min_samples_leaf':randint(1,25),'max_features':['sqrt',.5,1.]},
            'boosting':{'learning_rate':loguniform(.01,.3),'max_iter':randint(60,250),'max_leaf_nodes':randint(10,50),'l2_regularization':loguniform(1e-5,10)},
            'mlp':{'hidden_layer_sizes':[(32,),(64,),(64,32),(128,64)],'alpha':loguniform(1e-6,.1),'learning_rate_init':loguniform(1e-4,.01),'max_iter':[200,300]},
            'naive_bayes':{'var_smoothing':loguniform(1e-12,1e-3)}}
