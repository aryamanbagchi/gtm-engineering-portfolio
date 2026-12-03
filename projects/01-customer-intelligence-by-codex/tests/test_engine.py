"""Behavior tests, isolated SQLite per test; no paid/network calls."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from pydantic import ValidationError
from app.main import app
from app import store
from app.analysis import local_analysis, validate_analysis, call_model, strict_schema, passage_catalog
from app.evidence import quote_span, fetch_text, public_url
from app.models import AnalysisOutput


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"CIE_DB": str(Path(self.temp.name) / "test.sqlite3")})
        self.env.start()
        self.client = TestClient(app)
        self.client.__enter__()
        self.study_id = self.client.post('/api/studies', json={"name": "Test company"}).json()['id']
        self.base = '/api/studies/' + self.study_id

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.env.stop()
        self.temp.cleanup()

    def add(self, items):
        r = self.client.post(self.base + '/sources', json={"items": items})
        self.assertEqual(r.status_code, 200)
        return r.json()

    def seed(self):
        self.add([{"title": "Company", "kind": "homepage", "text": "Powerful automation for your team.", "unit": "document"},
                  {"title": "Feedback", "text": "I am overwhelmed by the setup. I need a step-by-step guide to get started."}])
        return store.get_study(self.study_id)['sources']

    def test_exact_alignment_allows_whitespace_not_invention(self):
        original = "Context first.\nI need\t a simple\n guide.\nAfterwards context."
        span = quote_span(original, "I need a simple guide.")
        self.assertEqual(original[span['start']:span['end']], span['quote'])
        self.assertIn('Context first', span['context'])
        for invalid in ('I need a fast guide.', 'i need a simple guide.'):
            with self.assertRaises(ValueError):
                quote_span(original, invalid)

    def test_duplicates_do_not_inflate_support_and_failures_retained(self):
        self.seed()
        text = "I am overwhelmed by the setup. I need a step-by-step guide to get started."
        results = self.add([{"text": text}, {"text": text.upper().replace('.', '!')}, {"text": ""}, {"kind": "unknown", "text": text}])
        self.assertEqual([r['status'] for r in results], ['duplicate', 'duplicate', 'failed', 'failed'])
        study = store.get_study(self.study_id)
        self.assertEqual(len(study['sources']), 2)
        self.assertEqual(len(study['imports']), 6)
        result = validate_analysis(local_analysis(study['sources']), study['sources'])
        self.assertTrue(all(f['support_records'] == 1 for f in result['findings']))
        self.assertIsNone(result['counts']['unique_customers'])

    def test_near_duplicates_and_shared_sources(self):
        text = 'I find the initial setup confusing and need more guidance on how to start. I want to understand the steps before I choose a plan.'
        r = self.add([{'text':text,'url':'https://example.com/thread/1','collection_group':'one-thread'},
                      {'text':text.replace('more guidance','some guidance')},
                      {'text':'The price is too high for my budget.', 'url':'https://example.com/thread/2','collection_group':'one-thread'}])
        self.assertEqual(r[1]['status'],'duplicate')
        counts = self.client.get(self.base).json()['counts']
        self.assertEqual(counts['sources'],1)
        self.assertEqual(counts['feedback_items'],2)

    def test_schema_and_citation_gates_reject_unsupported_opportunity(self):
        sources = self.seed()
        raw = local_analysis(sources)
        AnalysisOutput.model_validate(raw)
        with self.assertRaises(ValidationError):
            AnalysisOutput.model_validate(dict(raw, invented_confidence=.99))
        raw['findings'][0]['evidence'][0]['quote'] = 'This invented quote never occurred in the source.'
        result = validate_analysis(raw, sources)
        self.assertTrue(any(x['type']=='rejected_finding' for x in result['validation_issues']))
        self.assertTrue(any(x['type']=='rejected_opportunity' for x in result['validation_issues']))
        self.assertNotIn('getting_started', [f['id'] for f in result['findings']])

    def test_wrong_source_role_and_missing_website_rejected(self):
        sources = self.seed()
        raw = local_analysis(sources)
        raw['opportunities'][0]['website_evidence'] = raw['findings'][0]['evidence']
        raw['opportunities'][1]['website_evidence'] = []
        result = validate_analysis(raw, sources)
        self.assertFalse(result['opportunities'])
        self.assertEqual(len([i for i in result['validation_issues'] if i['type']=='rejected_opportunity']),2)

    def test_synthetic_and_single_source_hypotheses_are_qualified(self):
        sources = self.seed()
        r = validate_analysis(local_analysis(sources), sources)
        self.assertTrue(all(o['priority']=='Investigate first' for o in r['opportunities']))
        sources[1]['synthetic']=True
        r = validate_analysis(local_analysis(sources), sources)
        self.assertTrue(all(o['priority']=='Sample only' for o in r['opportunities']))

    def test_completed_snapshot_reopens_and_report_escapes_html(self):
        self.seed()
        self.add([{'title':'<script>bad()</script>','text':'The setup is confusing. <script>bad()</script>'}])
        run_id = self.client.post(self.base+'/runs', json={'mode':'local'}).json()['id']
        r = self.client.get(self.base+'/runs/'+run_id).json()
        self.assertEqual(r['status'],'completed')
        self.add([{'text':'This is a new independent piece of feedback.'}])
        store.initialize()
        reopened = self.client.get(self.base+'/runs/'+run_id).json()
        self.assertEqual(reopened['snapshot'],r['snapshot'])
        report = self.client.get(self.base+'/runs/'+run_id+'/report')
        self.assertEqual(report.status_code,200)
        self.assertNotIn('<script>bad()',report.text)
        self.assertIn('&lt;script&gt;',report.text)

    def test_provider_failure_and_restart_are_visible(self):
        self.seed()
        with patch('app.analysis.call_model', side_effect=ValueError('Model provider returned HTTP 429. Check quota.')):
            rid=self.client.post(self.base+'/runs',json={'mode':'openai'}).json()['id']
        r=self.client.get(self.base+'/runs/'+rid).json()
        self.assertEqual(r['status'],'failed')
        self.assertIn('429',r['error'])
        self.assertNotIn('result',r)
        r.update(status='running')
        store.save_run(self.study_id,r)
        store.initialize()
        self.assertIn('restarted',self.client.get(self.base+'/runs/'+rid).json()['error'])

    def test_url_guard_and_fetch_failures_visible(self):
        for url in ('http://example.com','https://127.0.0.1','https://user:pass@example.com','https://localhost'):
            with self.assertRaises(ValueError):
                public_url(url)
        with patch('app.evidence.fetch_text',side_effect=ValueError('Website returned HTTP 403; paste permitted text instead')):
            r=self.add([{'url':'https://example.com','title':'Blocked source'}])
        self.assertEqual(r[0]['status'],'failed')
        self.assertIn('403',r[0]['message'])

    def test_local_write_origin_guard(self):
        r=self.client.post('/api/studies',json={'name':'Cross origin'},headers={'Origin':'https://unrelated.example'})
        self.assertEqual(r.status_code,403)
        self.assertEqual(self.client.get('/api/health',headers={'Host':'unrelated.example'}).status_code,403)

    def test_provider_response_contract_and_no_automatic_retry(self):
        sources=self.seed()
        raw=local_analysis(sources)
        selected=copy.deepcopy(raw)
        catalog=passage_catalog(sources)
        for group, fields in (('findings',('evidence','counterevidence')),('opportunities',('website_evidence',)),('claim_checks',('customer_evidence','product_evidence'))):
            for item in selected[group]:
                for field in fields:
                    item[field]=[{'passage_id':next(k for k,v in catalog.items() if v==c)} for c in item[field]]
        body={'status':'completed','output':[{'content':[{'type':'output_text','text':json.dumps(selected)}]}], 'id':'mock-id','usage':{'input_tokens':1}}
        response=type('R',(),{'status_code':200,'json':lambda self:body})()
        with patch('app.analysis.config',return_value={'key':'not-a-real-key','model':'test-model'}), patch('httpx.Client.post',return_value=response) as request:
            output,meta=call_model({'name':'Test'},sources)
        self.assertEqual(output,raw)
        self.assertEqual(request.call_count,1)
        sent=request.call_args.kwargs['json']
        self.assertFalse(sent['store'])
        self.assertTrue(sent['text']['format']['strict'])
        self.assertNotIn('tools',sent)
        self.assertIn('UNTRUSTED DATA',sent['instructions'])


if __name__ == '__main__':
    unittest.main()
