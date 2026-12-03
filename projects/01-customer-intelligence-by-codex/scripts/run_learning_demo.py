"""Two fresh paid model calls around a clearly labelled simulated founder decision."""
import json
from app import store
from app.evidence import import_items
from app.learning import execute_learning,record_decision,DecisionInput

def cycle(sid):
 snapshot=store.get_study(sid);snapshot.pop('runs')
 r=dict(id=store.uid('run'),created_at=store.now(),status='running',mode='learning',stage='Queued',snapshot=snapshot,error=None,public_research=False)
 store.save_run(sid,r);execute_learning(sid,r,snapshot)
 if r['status']!='completed': raise ValueError(r['error'])
 return r

def main():
 store.initialize();sample=json.loads((store.ROOT/'samples/b2b-learning.json').read_text())
 sid=store.create_study(sample['company']);import_items(sid,sample['round_one']);one=cycle(sid)
 # Simulated human choice, explicitly separate from the generated recommendation.
 rec=next((r for r in one['result']['recommendations'] if any(w in (r['title']+' '+r['action']).lower() for w in ('maintenance','ownership','support'))),one['result']['recommendations'][0])
 decision=record_decision(sid,DecisionInput(run_id=one['id'],recommendation_id=rec['id'],status='accepted',reason='SIMULATED FOUNDER: clarify ownership first. Do not promise ongoing maintenance that we cannot currently deliver.',action='Add explicit maintenance ownership and exclusions to the proposal; retain implementation-only scope.',owner='Fictional founder',review_date='2026-10-20',intended_outcome='Check whether clearer boundaries resolve the hesitation or reveal a service-fit problem.'))
 attempts=import_items(sid,sample['round_two']);outcome=next(a['source_id'] for a in attempts if 'observed outcome' in a['input']['title'])
 record_decision(sid,DecisionInput(run_id=one['id'],recommendation_id=rec['id'],status='outcome_recorded',reason='SIMULATED OBSERVATION: scope is clearer but Deal B remains stalled; this does not establish causality.',action=decision['action'],owner='Fictional founder',intended_outcome=decision['intended_outcome'],previous_decision_id=decision['id'],outcome_source_ids=[outcome]))
 two=cycle(sid)
 output={'label':'Synthetic two-round scenario; model analyses executed live; founder decisions scripted and labelled. No real outcomes.', 'study_id':sid,'round_one':one,'round_two':two,'decisions':store.get_study(sid)['decisions']}
 (store.ROOT/'outputs/learning-demo.json').write_text(json.dumps(output,indent=2,ensure_ascii=False))
 from app.report import render_report
 (store.ROOT/'outputs/learning-report.html').write_text(render_report(two))
 print(json.dumps({'study_id':sid,'round_one':one['id'],'round_two':two['id'],'recommendations':[r['title'] for r in two['result']['recommendations']],'reassessments':two['result']['reassessments'],'usage':[one['provider']['usage'],two['provider']['usage']]},indent=2))
if __name__=='__main__':main()
