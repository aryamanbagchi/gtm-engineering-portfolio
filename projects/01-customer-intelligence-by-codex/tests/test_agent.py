"""Contract, privacy and review failure checks; network calls are mocked."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from app import store
from app.main import app
from app.agent import apply_review, public_brief, discovered_urls, company_kind, execute_agent
from app.analysis import local_analysis, passage_catalog


def reviewed(draft):
    return {"analysis": copy.deepcopy(draft), "brief": {"decision": "test_candidate", "summary": "A question to investigate.", "next_step": "Interview intended users.", "audience": "Beginners", "unanswered_questions": ["Is it current?"], "internal_data_needed": ["Recent authorised interviews"]},
            "reviews": [{"item_type": kind, "item_id": i["id"], "verdict": "retained", "reason": "Within the evidence scope", "remaining_gap": "Present relevance unknown", "evidence_fit": "supported_within_scope", "resource_check": "Supplied resources inspected", "alternative_explanation": "Different experience levels"} for group, kind in (("findings", "finding"), ("opportunities", "opportunity")) for i in draft[group]], "challenge": None}


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"CIE_DB": str(Path(self.temp.name)/"agent.sqlite3")})
        self.env.start()
        self.client = TestClient(app).__enter__()
        self.sid = self.client.post('/api/studies', json={"name": "Example", "audience": "Beginners", "context": "PRIVATE-CONTEXT", "question": "How should beginners start?"}).json()['id']
        self.base = '/api/studies/'+self.sid
        self.client.post(self.base+'/sources', json={"items": [
            {"kind": "homepage", "text": "Automation for your team with connected workflows.", "url": "https://example.com", "unit": "document"},
            {"kind": "feedback", "text": "I found the setup overwhelming and need a step-by-step guide.", "visibility": "internal"}]})
        self.snapshot = store.get_study(self.sid)
        self.snapshot.pop('runs')
        self.raw = local_analysis(self.snapshot['sources'])

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.env.stop()
        self.temp.cleanup()

    def test_search_boundary_excludes_internal_records_context_and_prior_findings(self):
        b = public_brief(self.snapshot)
        self.assertNotIn('PRIVATE-CONTEXT', json.dumps(b))
        self.assertNotIn('overwhelming', json.dumps(b))
        self.assertEqual(set(b), {'company_name', 'audience', 'question', 'homepage_url'})
        self.snapshot['sources'][0]['visibility'] = 'internal'
        self.assertEqual(public_brief(self.snapshot)['homepage_url'], '')

    def test_only_tool_metadata_urls_are_discovered_and_community_is_not_product_docs(self):
        body = {'output': [{'type': 'message', 'content': [{'text': 'https://invented.example', 'annotations': [{'type': 'url_citation', 'url': 'https://example.com/docs'}]}]},
                           {'type': 'web_search_call', 'action': {'sources': [{'url': 'https://example.com/docs?utm_source=a'}, {'url': 'file:///etc/passwd'}, {'url': 'https://user:pass@example.com'}, {'url': 'https://community.example.com/thread'}]}}]}
        urls = discovered_urls(body)
        self.assertEqual(len(urls), 2)
        self.assertFalse(any('invented' in i['url'] for i in urls))
        self.assertEqual(company_kind('https://community.example.com/thread', 'https://example.com'), 'discussion')
        self.assertEqual(company_kind('https://docs.example.com/start', 'https://example.com'), 'product_docs')
        self.assertEqual(company_kind('https://random.example/blog', 'https://example.com'), 'research_context')

    def test_review_must_account_for_every_item_and_cannot_introduce_advice(self):
        r = reviewed(self.raw)
        r['reviews'].pop()
        with self.assertRaises(ValueError):
            apply_review(self.raw, r, self.snapshot['sources'])
        r = reviewed(self.raw)
        r['analysis']['findings'][0]['id'] = 'new-invention'
        with self.assertRaises(ValueError):
            apply_review(self.raw, r, self.snapshot['sources'])

    def test_overstated_unchanged_or_unsupported_findings_are_withdrawn(self):
        r = reviewed(self.raw)
        first = r['reviews'][0]
        first['evidence_fit'] = 'overstated'
        result, _ = apply_review(self.raw, r, self.snapshot['sources'])
        self.assertNotIn(first['item_id'], [f['id'] for f in result['findings']])
        self.assertEqual(result['review'][0]['verdict'], 'withdrawn')
        r = reviewed(self.raw)
        r['reviews'][0]['evidence_fit'] = 'unsupported'
        r['analysis']['findings'][0]['interpretation'] = 'An altered but unsupported claim.'
        result, _ = apply_review(self.raw, r, self.snapshot['sources'])
        self.assertNotIn(first['item_id'], [f['id'] for f in result['findings']])

    def test_single_source_test_candidate_is_downgraded_and_challenge_quotes_checked(self):
        r = reviewed(self.raw)
        r['analysis']['findings'][0]['interpretation'] = 'One contributor reported difficulty; meaning needs review.'
        result, _ = apply_review(self.raw, r, self.snapshot['sources'])
        self.assertEqual(result['brief']['decision'], 'investigate')
        self.assertEqual(result['review'][0]['verdict'], 'revised')
        r['challenge'] = {'verdict': 'retained', 'previous_statement': 'Earlier', 'current_statement': 'Now', 'explanation': 'No additional support', 'evidence': []}
        result, _ = apply_review(self.raw, r, self.snapshot['sources'])
        self.assertEqual(result['challenge']['verdict'], 'inconclusive')
        r['challenge']['evidence'] = [{'source_id': self.snapshot['sources'][1]['id'], 'quote': 'This quotation was invented completely.'}]
        with self.assertRaises(ValueError):
            apply_review(self.raw, r, self.snapshot['sources'])

    def test_full_supplied_only_flow_persists_draft_and_review_without_search(self):
        r = reviewed(self.raw)
        catalog = passage_catalog(self.snapshot['sources'])
        for group, fields in (('findings', ('evidence', 'counterevidence')), ('opportunities', ('website_evidence',)), ('claim_checks', ('customer_evidence', 'product_evidence'))):
            for item in r['analysis'][group]:
                for field in fields:
                    item[field] = [{'passage_id': next(k for k, v in catalog.items() if v == c)} for c in item[field]]
        meta = {'model': 'mock', 'usage': {'total_tokens': 20}}
        with patch('app.agent.call_model', return_value=(self.raw, meta)), patch('app.provider.request', return_value=(r, meta, {})) as req:
            rid = self.client.post(self.base+'/runs', json={'mode': 'agent', 'public_research': False}).json()['id']
        run = self.client.get(self.base+'/runs/'+rid).json()
        self.assertEqual(run['status'], 'completed')
        self.assertEqual(req.call_count, 1)
        self.assertNotIn('search', req.call_args.kwargs)
        self.assertIn('draft_result', run)
        self.assertEqual(len(run['calls']), 2)
        self.assertTrue(run['result']['review'])
        self.assertIn('Reviewed decision brief', self.client.get(self.base+'/runs/'+rid+'/report').text)

    def test_agent_failure_retains_stage_history_and_no_final_result(self):
        with patch('app.provider.request', side_effect=ValueError('Provider returned HTTP 429 during planning')):
            rid = self.client.post(self.base+'/runs', json={'mode': 'agent'}).json()['id']
        r = self.client.get(self.base+'/runs/'+rid).json()
        self.assertEqual(r['status'], 'failed')
        self.assertTrue(r['events'])
        self.assertIn('429', r['error'])
        self.assertNotIn('result', r)
        bad = self.client.post(self.base+'/runs', json={'mode': 'agent', 'parent_run_id': rid, 'finding_id': 'f1'})
        self.assertEqual(bad.status_code, 422)

    def test_internal_and_public_copies_retain_separate_access_provenance(self):
        item = {'text': self.snapshot['sources'][1]['text'], 'visibility': 'public'}
        out = self.client.post(self.base+'/sources', json={'items': [item, item]}).json()
        self.assertEqual([i['status'] for i in out], ['processed', 'duplicate'])
        self.assertEqual(len(store.get_study(self.sid)['sources']), 3)

    def test_public_workflow_executes_three_narrow_searches_and_keeps_failed_reads(self):
        r = reviewed(self.raw)
        catalog = passage_catalog(self.snapshot['sources'])
        for group, fields in (('findings', ('evidence', 'counterevidence')), ('opportunities', ('website_evidence',)), ('claim_checks', ('customer_evidence', 'product_evidence'))):
            for item in r['analysis'][group]:
                for field in fields:
                    item[field] = [{'passage_id': next(k for k,v in catalog.items() if v==c)} for c in item[field]]
        plan = {'decision':'Investigate starting paths','audience':'Beginners','tasks':[{'question':'Check '+purpose,'query':'Example '+purpose,'purpose':purpose} for purpose in ('customer_experience','existing_resources','counterevidence')],'stopping_rule':'Three searches, six reads'}
        meta = {'model':'mock','usage':{'total_tokens':10}}
        body = {'output':[{'type':'web_search_call','action':{'sources':[{'url':'https://public.example/thread'}]}}]}
        outputs = [(plan,meta,{})]+[('Summary',dict(meta,search_calls=1),body)]*3+[(r,meta,{})]
        with patch('app.agent.call_model', return_value=(self.raw,meta)), patch('app.provider.request', side_effect=outputs) as req, patch('app.evidence.fetch_text',side_effect=ValueError('Website returned HTTP 403')):
            rid = self.client.post(self.base+'/runs',json={'mode':'agent','public_research':True}).json()['id']
        run = self.client.get(self.base+'/runs/'+rid).json()
        self.assertEqual(run['status'],'completed')
        self.assertEqual(len(run['calls']),6)
        self.assertEqual(len([c for c in req.call_args_list if c.kwargs.get('search')]),3)
        for call in req.call_args_list[1:4]:
            self.assertIsInstance(call.args[1],str)
            self.assertNotIn('PRIVATE-CONTEXT',call.args[1])
            self.assertNotIn('overwhelming',call.args[1])
        self.assertEqual(run['research']['attempts'][0]['status'],'failed')
        self.assertTrue(any('could not be processed' in l for l in run['result']['limitations']))

    def test_catalog_retains_long_paragraphs_alongside_short_ones(self):
        source=copy.deepcopy(self.snapshot['sources'][1])
        source['text']='Brief introduction.\n\n'+('Long context about the task and barrier. '*120)
        catalog=passage_catalog([source])
        self.assertGreater(sum(len(c['quote']) for c in catalog.values()),4000)
        from app.evidence import quote_span
        for c in catalog.values():
            self.assertTrue(quote_span(source['text'],c['quote']))

    def test_generation_contract_limits_website_citations_to_homepage(self):
        from app.analysis import strict_schema
        sources=self.snapshot['sources']
        catalog=passage_catalog(sources)
        schema=strict_schema(catalog,sources)
        allowed=schema['$defs']['Opportunity']['properties']['website_evidence']['items']['properties']['passage_id']['enum']
        self.assertTrue(allowed)
        self.assertTrue(all(catalog[i]['source_id']==sources[0]['id'] for i in allowed))
        schema=strict_schema(passage_catalog(sources[1:]),sources[1:])
        self.assertEqual(schema['$defs']['Opportunity']['properties']['website_evidence']['maxItems'],0)
