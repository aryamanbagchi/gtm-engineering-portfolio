import copy,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from app.main import app
from app import store
from app.learning import retrieve,latest_decisions,validate_output
from app.analysis import passage_catalog

class LearningTests(unittest.TestCase):
 def setUp(self):
  self.temp=tempfile.TemporaryDirectory();self.env=patch.dict(os.environ,{'CIE_DB':str(Path(self.temp.name)/'test.sqlite3')});self.env.start()
  self.client=TestClient(app).__enter__();self.sid=self.client.post('/api/learning-demo',json={}).json()['id'];self.base='/api/studies/'+self.sid
 def tearDown(self):
  self.client.__exit__(None,None,None);self.env.stop();self.temp.cleanup()
 def output(self):
  s=store.get_study(self.sid);selected,_=retrieve(s);catalog=passage_catalog(selected);ref=next(k for k,v in catalog.items() if next(s for s in selected if s['id']==v['source_id'])['role']=='customer')
  return {'summary':'Synthetic scenario','recommendations':[{'id':'ownership','title':'Clarify ownership','observation':'Some buyers ask who maintains it.','action':'Clarify maintenance ownership','rationale':'Scope clarity warrants investigation.','evidence':[{'passage_id':ref}],'counterevidence':[],'uncertainty':'Not causal proof','evaluation':'Interview buyers'}],'reassessments':[],'unanswered_questions':[],'limitations':[]}
 def cycle(self,raw=None):
  with patch('app.provider.request',return_value=(raw or self.output(),{'model':'mock','usage':{}},{})):
   rid=self.client.post(self.base+'/runs',json={'mode':'learning'}).json()['id']
  return self.client.get(self.base+'/runs/'+rid).json()
 def body(self,r):
  return dict(run_id=r['id'],recommendation_id='ownership',status='accepted',reason='Clarify before expanding scope',action='Clarify ownership',owner='Demo founder',intended_outcome='Observe whether concern persists')
 def test_two_cycles_preserve_decisions_new_sources_and_original_snapshot(self):
  first=self.cycle();self.assertEqual(first['status'],'completed')
  decision=self.client.post(self.base+'/decisions',json=self.body(first));self.assertEqual(decision.status_code,200)
  self.client.post(self.base+'/demo-round-two',json={})
  raw=self.output();raw['reassessments']=[dict(decision_id=decision.json()['id'],verdict='revise',explanation='New support need needs investigation',next_action='Investigate service fit',evidence=raw['recommendations'][0]['evidence'])]
  second=self.cycle(raw);self.assertEqual(second['status'],'completed');self.assertEqual(len(second['new_source_ids']),4);self.assertEqual(second['previous_cycle_id'],first['id'])
  self.assertEqual(len(second['snapshot']['decisions']),1);self.assertEqual(first['snapshot']['decisions'],[])
  store.initialize();self.assertEqual(self.client.get(self.base+'/runs/'+first['id']).json()['snapshot'],first['snapshot'])
  report=self.client.get(self.base+'/runs/'+second['id']+'/report').text;self.assertIn('Human decision history',report);self.assertIn('Clarify ownership',report)
 def test_foreign_references_and_outcomes_without_sources_rejected(self):
  r=self.cycle();b=self.body(r);b['recommendation_id']='invented';self.assertEqual(self.client.post(self.base+'/decisions',json=b).status_code,422)
  b=self.body(r);b['outcome_source_ids']=['foreign'];self.assertEqual(self.client.post(self.base+'/decisions',json=b).status_code,422)
  b=self.body(r);b['status']='outcome_recorded';self.assertEqual(self.client.post(self.base+'/decisions',json=b).status_code,422)
 def test_append_only_supersession_and_duplicate_demo_import(self):
  r=self.cycle();b=self.body(r);one=self.client.post(self.base+'/decisions',json=b).json()
  b.update(status='postponed',previous_decision_id=one['id']);two=self.client.post(self.base+'/decisions',json=b).json()
  self.assertEqual(self.client.post(self.base+'/decisions',json=b).status_code,422)
  ds=store.get_study(self.sid)['decisions'];self.assertEqual(len(ds),2);self.assertEqual(latest_decisions(ds)[0]['id'],two['id'])
  self.client.post(self.base+'/demo-round-two',json={});out=self.client.post(self.base+'/demo-round-two',json={}).json();self.assertTrue(all(x['status']=='duplicate' for x in out))
 def test_missing_reassessment_or_false_quote_fails_visibly(self):
  r=self.cycle();self.client.post(self.base+'/decisions',json=self.body(r));failed=self.cycle();self.assertEqual(failed['status'],'failed');self.assertNotIn('result',failed)
  raw=self.output();raw['recommendations'][0]['evidence']=[{'passage_id':'invented'}];failed=self.cycle(raw);self.assertEqual(failed['status'],'failed')
 def test_retrieval_budget_exclusions_and_service_truth_separation(self):
  s=store.get_study(self.sid);selected,excluded=retrieve(s,budget=700);self.assertLessEqual(sum(len(x['text']) for x in selected),700);self.assertTrue(excluded)
  selected,_=retrieve(s);catalog=passage_catalog(selected);raw=self.output();companyref=next(k for k,v in catalog.items() if next(s for s in selected if s['id']==v['source_id'])['role']=='company');raw['recommendations'][0]['evidence']=[{'passage_id':companyref}]
  with self.assertRaises(ValueError):validate_output(raw,catalog,selected,[],[])
