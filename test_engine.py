import unittest,numpy as np
from engine import demo,run
class DomainTests(unittest.TestCase):
 def test_classification(self):
  c=demo();r=run(c);self.assertEqual(r['metrics']['Experiments'],c['budget']);self.assertGreater(r['metrics']['Balanced accuracy'],.7);self.assertEqual(r['tables']['Data audit'][4]['value'],'balanced_accuracy')
 def test_regression(self):
  rng=np.random.default_rng(63);rows=[{'x':float(x),'z':float(z),'target':float(3*x-2*z+rng.normal(0,.05))} for x,z in rng.normal(size=(140,2))]
  r=run(dict(records=rows,target='target',task='regression',budget=3,seed=23,folds=3));self.assertLess(r['metrics']['MAE'],r['metrics']['Dummy MAE']);self.assertEqual(r['status'],'Validated')
 def test_target_copy_and_duplicates(self):
  c=demo()
  for row in c['records']:row['copy']=row['target']
  c['records'].append(c['records'][0].copy());r=run(c);self.assertEqual(r['tables']['Data audit'][0]['value'],1);self.assertIn('copy',r['tables']['Data audit'][1]['value'])
 def test_invalid(self):
  for change in [{'records':[]},{'budget':0},{'target':'missing'},{'folds':8},{'task':'bad'}]:
   with self.assertRaises(ValueError):run(dict(demo(),**change))

 def test_invalid_regression_infinity(self):
  c=demo();c['task']='regression'
  for i,r in enumerate(c['records']):r['target']=str(i)
  c['records'][1]['target']='inf'
  with self.assertRaises(ValueError):run(c)
 def test_confusion_reconciles(self):
  c=demo();c['budget']=3;r=run(c)
  self.assertEqual(sum(x['count'] for x in r['tables']['Holdout diagnostics']),r['tables']['Data audit'][3]['value'])
