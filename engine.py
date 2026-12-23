"""ResearchForge: adaptive CPU tabular experimentation with locked test verification."""
import math, time
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder,StandardScaler
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split,StratifiedKFold,KFold,cross_val_score
from sklearn.dummy import DummyClassifier,DummyRegressor
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.ensemble import RandomForestClassifier,RandomForestRegressor,ExtraTreesClassifier,ExtraTreesRegressor
from sklearn.metrics import balanced_accuracy_score,f1_score,mean_absolute_error,r2_score,confusion_matrix
TITLE='ResearchForge AI'
def demo():
    # Non-medical, reproducible synthetic tabular classification.
    rng=np.random.default_rng(7);n=320
    x=rng.normal(size=(n,5));group=rng.choice(['A','B','C'],n);score=1.3*x[:,0]-.8*x[:,1]+.7*(group=='C')+rng.normal(0,.8,n)
    rows=[dict(a=round(float(v[0]),4),b=round(float(v[1]),4),c=round(float(v[2]),4),d=round(float(v[3]),4),e=round(float(v[4]),4),group=str(g),target=int(y)) for v,g,y in zip(x,group,score>.2)]
    for i in range(0,n,23):rows[i]['b']=None
    return {'records':rows,'target':'target','task':'classification','budget':5,'seed':42,'folds':3}
def validate(c):
    if not isinstance(c,dict):raise ValueError('Expected JSON object')
    rows=c.get('records');target=c.get('target');task=c.get('task');seed=c.get('seed',42);budget=c.get('budget',5);folds=c.get('folds',3)
    if not isinstance(rows,list) or not 60<=len(rows)<=5000 or not all(isinstance(r,dict) for r in rows):raise ValueError('Use 60–5000 tabular records')
    if not isinstance(target,str) or not target or task not in ('classification','regression'):raise ValueError('Specify target and classification/regression')
    if type(seed)!=int or not 0<=seed<2**31 or type(budget)!=int or not 3<=budget<=9 or type(folds)!=int or not 2<=folds<=5:raise ValueError('Invalid seed, budget (3–9) or folds (2–5)')
    columns=list(rows[0])
    if target not in columns or not 2<=len(columns)<=41 or any(set(r)!=set(columns) for r in rows):raise ValueError('Rows need identical columns, including target (1–40 features)')
    for r in rows:
        for v in r.values():
            if v is not None and (type(v) not in (int,float,str,bool) or (type(v) in (float,int) and (not math.isfinite(v) or abs(v)>1e12)) or (isinstance(v,str) and len(v)>200)):raise ValueError('Only finite scalar values or null are allowed')
    d=pd.DataFrame(rows)
    if d[target].isna().any():raise ValueError('Target contains missing values')
    x=d.drop(columns=target).copy();y=d[target]
    if task=='classification':
        y=y.astype(str)
        counts=y.value_counts()
        if not 2<=len(counts)<=12 or counts.min()<max(12,2*folds+4):raise ValueError('Classification requires 2–12 classes and enough records per class')
    else:
        y=pd.to_numeric(y,errors='coerce')
        if y.isna().any() or not np.isfinite(y.to_numpy()).all() or y.abs().max()>1e12 or y.nunique()<3:raise ValueError('Regression target must be numeric and variable')
    numeric=[];categorical=[];rejected=[]
    for col in x:
        if x[col].isna().all():rejected.append(col);continue
        # Reject exact target copies and unique identifiers, not all correlation.
        if x[col].astype(str).equals(d[target].astype(str)):rejected.append(col);continue
        if pd.api.types.is_numeric_dtype(x[col]) and not pd.api.types.is_bool_dtype(x[col]):numeric.append(col)
        else:
            if x[col].nunique()>min(100,max(20,len(x)//3)):rejected.append(col);continue
            x[col]=x[col].map(lambda v:str(v) if pd.notna(v) else np.nan);categorical.append(col)
    if not numeric and not categorical:raise ValueError('No useful non-target features remain')
    return x[numeric+categorical],y,numeric,categorical,rejected,task,seed,budget,folds
def options(task,seed):
    if task=='classification':
        return {'Dummy':DummyClassifier(strategy='most_frequent'),'Linear C=1':LogisticRegression(max_iter=500,random_state=seed),'Random forest depth 6':RandomForestClassifier(n_estimators=60,max_depth=6,random_state=seed,n_jobs=1),'Extra trees depth 8':ExtraTreesClassifier(n_estimators=60,max_depth=8,random_state=seed,n_jobs=1),'Linear C=0.1':LogisticRegression(C=.1,max_iter=500,random_state=seed),'Linear C=10':LogisticRegression(C=10,max_iter=500,random_state=seed),'Random forest depth 12':RandomForestClassifier(n_estimators=80,max_depth=12,random_state=seed,n_jobs=1),'Extra trees depth 12':ExtraTreesClassifier(n_estimators=80,max_depth=12,random_state=seed,n_jobs=1),'Random forest leaf 5':RandomForestClassifier(n_estimators=80,min_samples_leaf=5,random_state=seed,n_jobs=1)}
    return {'Dummy':DummyRegressor(strategy='median'),'Ridge alpha 1':Ridge(alpha=1),'Random forest depth 6':RandomForestRegressor(n_estimators=60,max_depth=6,random_state=seed,n_jobs=1),'Extra trees depth 8':ExtraTreesRegressor(n_estimators=60,max_depth=8,random_state=seed,n_jobs=1),'Ridge alpha 0.1':Ridge(alpha=.1),'Ridge alpha 10':Ridge(alpha=10),'Random forest depth 12':RandomForestRegressor(n_estimators=80,max_depth=12,random_state=seed,n_jobs=1),'Extra trees depth 12':ExtraTreesRegressor(n_estimators=80,max_depth=12,random_state=seed,n_jobs=1),'Random forest leaf 5':RandomForestRegressor(n_estimators=80,min_samples_leaf=5,random_state=seed,n_jobs=1)}
def run(c):
    x,y,num,cat,rejected,task,seed,budget,folds=validate(c);classification=task=='classification'
    # Exact duplicate rows must not straddle partitions. Remove duplicates including label; conflicting targets remain an explicit caveat.
    if '__rf_target__' in x:raise ValueError('Reserved feature name __rf_target__')
    combined=x.copy();combined['__rf_target__']=y.to_numpy()
    keep=~combined.duplicated();duplicate_count=int((~keep).sum());x=x.loc[keep];y=y.loc[keep]
    if len(x)<60:raise ValueError('Insufficient distinct records after deduplication')
    if x.duplicated().any():raise ValueError('Identical feature rows with conflicting targets; resolve groups before evaluation')
    if classification and y.value_counts().min()<max(12,2*folds+4):raise ValueError('Insufficient distinct samples per class after deduplication')
    xtr,xte,ytr,yte=train_test_split(x,y,test_size=.25,random_state=seed,stratify=y if classification else None)
    transformers=[]
    if num:transformers.append(('numeric',Pipeline([('impute',SimpleImputer(strategy='median')),('scale',StandardScaler())]),num))
    if cat:transformers.append(('categorical',Pipeline([('impute',SimpleImputer(strategy='most_frequent')),('encode',OneHotEncoder(handle_unknown='ignore',sparse_output=False))]),cat))
    def pipe(m):return Pipeline([('preprocess',ColumnTransformer(transformers)),('model',m)])
    cv=StratifiedKFold(folds,shuffle=True,random_state=seed) if classification else KFold(folds,shuffle=True,random_state=seed)
    scoring='balanced_accuracy' if classification else 'neg_mean_absolute_error'
    models=options(task,seed);keys=list(models);results=[];trace=[{'tool':'prepare','reason':f'Train={len(xtr)}, locked holdout={len(xte)}; fold-local transforms','status':'complete'}]
    def attempt(name):
        start=time.perf_counter()
        scores=cross_val_score(pipe(models[name]),xtr,ytr,cv=cv,scoring=scoring,n_jobs=1,error_score='raise')
        row={'model':name,'cv_score':round(float(scores.mean()),6),'cv_std':round(float(scores.std()),6),'seconds':round(time.perf_counter()-start,3)}
        results.append(row);trace.append({'tool':'experiment','reason':f'{name}: {scoring} {row["cv_score"]:.4f}','status':'complete'})
    for name in keys[:min(4,budget)]:attempt(name)
    while len(results)<budget:
        chosen=max(results,key=lambda r:r['cv_score']-.1*r['cv_std'])['model']
        unused=[k for k in keys if k not in {r['model'] for r in results}]
        family=chosen.split()[0];candidate=next((k for k in unused if k.startswith(family)),unused[0])
        attempt(candidate)
    selected=max(results,key=lambda r:r['cv_score']-.1*r['cv_std'])['model'];m=pipe(models[selected]);m.fit(xtr,ytr);pred=m.predict(xte)
    b=pipe(models['Dummy']).fit(xtr,ytr).predict(xte)
    if classification:
        hold={'Balanced accuracy':round(float(balanced_accuracy_score(yte,pred)),5),'Macro F1':round(float(f1_score(yte,pred,average='macro',zero_division=0)),5),'Dummy balanced accuracy':round(float(balanced_accuracy_score(yte,b)),5)}
        okay=hold['Balanced accuracy']>=hold['Dummy balanced accuracy']
        labels=sorted(yte.unique());matrix=confusion_matrix(yte,pred,labels=labels);diagnostics=[{'actual':a,'predicted':b,'count':int(matrix[i,j])} for i,a in enumerate(labels) for j,b in enumerate(labels)]
    else:
        hold={'MAE':round(float(mean_absolute_error(yte,pred)),5),'R²':round(float(r2_score(yte,pred)),5),'Dummy MAE':round(float(mean_absolute_error(yte,b)),5)}
        okay=hold['MAE']<=hold['Dummy MAE']
        residual=yte.to_numpy()-pred;diagnostics=[{'metric':'Mean residual','value':round(float(residual.mean()),5)},{'metric':'Median absolute error','value':round(float(np.median(abs(residual))),5)},{'metric':'90th percentile absolute error','value':round(float(np.quantile(abs(residual),.9)),5)}]
    trace.append({'tool':'locked_holdout','reason':'Fit selected candidate on training partition and evaluate only once against dummy','status':'complete'})
    return {'status':'Validated' if okay else 'Needs review','metrics':{'Selected model':selected,'Distinct records':len(x),'Experiments':len(results),**hold},'summary':f'{selected} selected by cross-validation score penalized by 0.1 × fold variability. Holdout remains separate from search; {"beats or equals" if okay else "does not beat"} dummy baseline.','trace':trace,'tables':{'Experiment leaderboard':sorted(results,key=lambda r:-r['cv_score']),'Data audit':[{'check':'Exact duplicate records removed','value':duplicate_count},{'check':'Excluded features','value':', '.join(rejected) or 'None'},{'check':'Train records','value':len(xtr)},{'check':'Locked holdout records','value':len(xte)},{'check':'Scoring','value':scoring}],'Holdout diagnostics':diagnostics,'Holdout examples':[{'actual':str(a),'predicted':str(p)} for a,p in zip(yte.iloc[:12],pred[:12])]},'chart':{'title':'Cross-validation score (higher is better; regression uses negative MAE)','labels':[r['model'] for r in results],'values':[r['cv_score'] for r in results]},'limitations':['Synthetic default dataset; uploaded datasets require domain validation.','Random IID split; unsuitable for time-series or grouped samples without group-aware design.','Exact-target and duplicate heuristics are not complete leakage detection.','No external test data or deployment claim. No GPU or live LLM required.']}
