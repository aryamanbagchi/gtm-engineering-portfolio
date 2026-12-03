"""Five synthetic semantic traps, one bounded reviewer request. Explicit --live required."""
import argparse
import json
from app import provider, store
from app.agent import ReviewedOutput, restore_citations, apply_review, skill
from app.analysis import passage_catalog


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--live', action='store_true')
    options = parser.parse_args()
    data = json.loads((store.ROOT/'evals/cases.json').read_text())
    if not options.live:
        print('Five synthetic cases ready. Use --live for one paid review-model request. No request made.')
        return
    sources, findings = [], []
    for case in data['cases']:
        source = dict(id='eval_'+case['id'], title='Synthetic '+case['id'], kind='sample', role='customer', synthetic=True,
            visibility='public', unit='feedback_item', text=case['text'], published_at=case['date'], collected_at=store.now(), url='', collection_group='', provenance=data['label'])
        sources.append(source)
        findings.append(dict(id=case['id'], category='problem' if case['id']!='supported' else 'desired_outcome', title=case['bad_title'],
            interpretation=case['bad_interpretation'], evidence=[{'source_id':source['id'],'quote':source['text']}], counterevidence=[], qualification='Synthetic evaluation case.'))
    sources.append(dict(id='eval_docs', title='Synthetic current product documentation', role='company', kind='product_docs', synthetic=True,
        visibility='public', unit='document', text='Our current getting-started guide provides a worked beginner example and setup instructions. A separate integration requires configuration with its provider.',
        published_at='2026-10-04', collected_at=store.now(), url='', collection_group='', provenance=data['label']))
    draft = dict(findings=findings, opportunities=[], claim_checks=[], limitations=[data['label']])
    catalog = passage_catalog(sources)
    schema = ReviewedOutput.model_json_schema()
    schema['$defs']['Citation'] = {'type':'object','properties':{'passage_id':{'type':'string','enum':list(catalog)}},'required':['passage_id'],'additionalProperties':False}
    reviewed, meta, _ = provider.request(skill('critical-review')+'\n'+skill('experiment-design'),
        {'company':{'name':'Fictional workflow product','audience':'Beginners','research_question':'Which concerns have actual support?'},
         'source_metadata':[{k:v for k,v in s.items() if k!='text'} for s in sources], 'passage_catalog':catalog,'draft':draft,'previous_finding':None},
        schema,'semantic_evaluation',tokens=5500,reviewer=True)
    restore_citations(reviewed['analysis'],catalog)
    result, _ = apply_review(draft,reviewed,sources)
    actual = {r['item_id']:r['verdict'] for r in result['review']}
    checks = [dict(id=c['id'], expected=c['acceptable_verdicts'], actual=actual[c['id']], passed=actual[c['id']] in c['acceptable_verdicts'],human_expectation=c['human_expectation']) for c in data['cases']]
    output = dict(label=data['label'], measured='Expected review actions on five authored traps; not real-world accuracy or independent human evaluation.',
        checks=checks,provider=meta,reviewed=reviewed,result=result)
    (store.ROOT/'outputs/review-evaluation.json').write_text(json.dumps(output,indent=2,ensure_ascii=False))
    print(json.dumps({'passed':sum(c['passed'] for c in checks),'cases':len(checks),'checks':checks,'usage':meta['usage']},indent=2))


if __name__=='__main__':
    main()
