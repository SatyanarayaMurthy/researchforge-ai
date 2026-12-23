"""Repeated independent holdout evaluation on bundled benchmark datasets."""
import argparse,json
from pathlib import Path
import numpy as np
from engine import demo,run

from sklearn.datasets import load_wine,load_diabetes
def benchmark():
    results=[]
    for name,loader,task in [('UCI Wine',load_wine,'classification'),('Diabetes regression benchmark',load_diabetes,'regression')]:
        frame=loader(as_frame=True).frame
        records=frame.to_dict(orient='records')
        for seed in (19,42,71):
            r=run(dict(records=records,target='target',task=task,budget=5,seed=seed,folds=3))
            results.append(dict(dataset=name,task=task,seed=seed,status=r['status'],**r['metrics']))
    return {'datasets':'bundled scikit-learn toy benchmarks; no external download','runs':results,'limitations':'Not clinical decision support; small benchmark datasets and overlapping repeated holdouts; no significance claims.'}

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=Path('benchmark-results.json'));a=p.parse_args()
    result=benchmark();a.output.write_text(json.dumps(result,indent=2,allow_nan=False)+'\n');print(json.dumps(result,indent=2,allow_nan=False))
if __name__=='__main__':main()
