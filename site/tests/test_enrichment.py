"""Independent bounded enrichment checks. All network operations are mocked."""
import copy,json,os,runpy,sys,tempfile,unittest
import yaml
from pathlib import Path
from unittest.mock import Mock,patch
SITE=Path(__file__).resolve().parents[1];sys.path.insert(0,str(SITE))
import enrichment as e
import collect
from topics_schema import validate_archive

CONFIG={**e.DEFAULTS,'enabled':True}
def item(i='a',**kw):
 return {'id':i,'title':'Public paper','url':'https://www.nature.com/articles/s41586-026-12345-0','doi':'10.1038/s41586-026-12345-0','group':'science','published_at':'2026-10-13','first_seen':'2026-10-13','type':'paper','excerpt':'Public abstract',**kw}
def response(chunks=(b'<html>Public</html>',),url='https://arxiv.org/html/2601.12345'):
 r=Mock(status_code=200,headers={'Content-Type':'text/html'},url=url);r.__enter__=Mock(return_value=r);r.__exit__=Mock(return_value=False);r.iter_content.return_value=iter(chunks);return r
class EnrichmentTests(unittest.TestCase):
 def test_public_evidence_and_existing_summary_skipped(self):
  with patch.object(e,'public_text',return_value={'kind':'public_html','text':'A'*900,'url':'https://www.nature.com/article'}) as public:
   data,r=e.enrich([item(),item('old',summary='Keep original')],[],CONFIG)
  self.assertEqual(set(data),{'a'});self.assertEqual(public.call_count,1);self.assertEqual(r['public_html'],1)
 def test_arxiv_conversion_and_bounded_text(self):
  with patch.object(e.requests,'get',return_value=response()) as get,patch.object(e.trafilatura,'extract',return_value='A'*40000):
   out=e.public_text('https://arxiv.org/pdf/2601.12345v2.pdf',e.EXTRA_HOSTS,CONFIG)
  self.assertEqual(get.call_args.args[0],'https://arxiv.org/html/2601.12345v2');self.assertEqual(len(out['text']),12000);self.assertEqual(get.call_args.kwargs['timeout'],12);self.assertTrue(get.call_args.kwargs['stream']);self.assertFalse(get.call_args.kwargs['allow_redirects'])
 def test_unsafe_urls_and_ports_rejected(self):
  for url in ['http://arxiv.org/a','https://127.0.0.1/a','https://localhost/a','https://arxiv.org.evil/a','https://user:secret@arxiv.org/a','https://arxiv.org:444/a']:
   with self.subTest(url=url),self.assertRaises(ValueError):e.checked_url(url,e.EXTRA_HOSTS)
 def test_redirect_private_target_never_requested(self):
  r=response();r.status_code=302;r.headers={'Location':'https://127.0.0.1/private'}
  with patch.object(e.requests,'get',return_value=r) as get,self.assertRaises(ValueError):e.public_text('https://arxiv.org/abs/2601.12345',e.EXTRA_HOSTS,CONFIG)
  self.assertEqual(get.call_count,1)
 def test_html_document_size_guard(self):
  with patch.object(e.requests,'get',return_value=response([b'x'*65536]*31)),patch.object(e.trafilatura,'extract') as extract,self.assertRaises(ValueError):e.public_text('https://arxiv.org/abs/2601.12345',e.EXTRA_HOSTS,CONFIG)
  extract.assert_not_called()
 def test_challenge_is_not_evidence(self):
  with patch.object(e.requests,'get',return_value=response()),patch.object(e.trafilatura,'extract',return_value='Access denied '+'x'*900),self.assertRaises(ValueError):e.public_text('https://arxiv.org/html/2601.12345',e.EXTRA_HOSTS,CONFIG)
 def test_public_failure_falls_back_without_mutating_items(self):
  rows=[item(str(i)) for i in range(5)];before=copy.deepcopy(rows)
  with patch.object(e,'public_text',side_effect=ValueError('PRIVATE_HTML')) as public:
   data,r=e.enrich(rows,[],{**CONFIG,'max_items':3})
  self.assertEqual(public.call_count,3);self.assertFalse(data);self.assertEqual(rows,before)
  self.assertEqual(r,{'status':'partial','attempted':3,'public_html':0,'fallback':3})
 def test_retired_settings_cannot_enable_an_external_call(self):
  with patch.dict(os.environ,{'CUSTOM_CONFIG':json.dumps({'enrichment':{**CONFIG,'bohr_enabled':True,'bohr_daily_calls':100,'bohr_payment_source':'balance'}})},clear=True):
   self.assertEqual(e.settings(),CONFIG)
 def test_settings_reject_unbounded_or_unknown_config(self):
  for change in [{'max_chars':24001},{'max_items':25},{'timeout':31},{'enabled':'yes'},{'private_key':'x'}]:
   with self.subTest(change=change),patch.dict(os.environ,{'CUSTOM_CONFIG':json.dumps({'enrichment':change})}),self.assertRaises(ValueError):e.settings()
 def test_summary_public_inputs_only_and_basis_has_no_text(self):
  row=item(private_reference='PRIVATE_REF');content={'kind':'public_html','text':'Public limitation','url':'https://doi.org/'+row['doi'],'sha256':'a'*64}
  reply=Mock();reply.json.return_value={'choices':[{'message':{'content':'Public summary'}}]}
  with patch.dict(os.environ,{'OPENAI_API_KEY':'SYNTHETIC','OPENAI_API_BASE':'https://mock.invalid/v1'}),patch.object(collect,'summary_config',return_value='synthetic'),patch.object(collect,'summary_options',return_value={'max_tokens':1024}),patch.object(collect.requests,'post',return_value=reply) as post:
   result=collect.summarize([row],1,{'a':content})
  self.assertEqual(result['generated'],1);self.assertNotIn('PRIVATE',json.dumps(post.call_args.kwargs['json']));self.assertEqual(set(row['summary_basis']),{'kind','url','sha256','chars'});self.assertNotIn('text',row['summary_basis'])
 def test_existing_summary_not_regenerated(self):
  row=item(summary='Original');before=copy.deepcopy(row)
  with patch.dict(os.environ,{'OPENAI_API_KEY':'x','OPENAI_API_BASE':'https://mock.invalid'}),patch.object(collect,'summary_config',return_value='synthetic'),patch.object(collect.requests,'post') as post:collect.summarize([row],1,{'a':{'text':'new'}})
  post.assert_not_called();self.assertEqual(row,before)
 def test_basis_schema_rejects_raw_evidence_fields(self):
  payload={'schema_version':2,'items':[{'id':'a','summary_basis':{'kind':'public_html','url':'https://example.org','sha256':'a'*64,'chars':800}}],'taxonomy':{'topics':[]}}
  validate_archive(payload);payload['items'][0]['summary_basis']['text']='PRIVATE_TEXT'
  with self.assertRaises(ValueError):validate_archive(payload)
 def test_site_configuration_removed_before_upstream(self):
  with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'CUSTOM_CONFIG':json.dumps({'enrichment':{'enabled':True},'email':{'smtp':'private'},'llm':{'model':'synthetic'}})}):
   (Path(d)/'config').mkdir();old=os.getcwd()
   try:os.chdir(d);runpy.run_path(str(SITE/'prepare_config.py'));text=(Path(d)/'config/custom.yaml').read_text()
   finally:os.chdir(old)
  self.assertNotIn('enrichment',text);self.assertNotIn('smtp',text);self.assertIn('synthetic',text)
 def test_workflow_keeps_publication_without_retired_provider(self):
  text=(SITE.parent/'.github/workflows/ai4s-pages.yml').read_text()
  self.assertNotRegex(text.lower(),r'bohrium|bohr_|bohr-cli|\.bohr-budget')
  workflow=yaml.safe_load(text)
  self.assertIn('deploy',workflow['jobs'])
  steps=workflow['jobs']['build']['steps']
  self.assertTrue(any(step.get('id')=='collect' for step in steps))
  self.assertFalse(workflow['concurrency']['cancel-in-progress'])
 def test_merge_summary_basis_tracks_only_current_summary(self):
  old_basis={'kind':'public_html','url':'https://example.org/old','sha256':'a'*64,'chars':900}
  new_basis={'kind':'public_html','url':'https://doi.org/10.1038/new','sha256':'b'*64,'chars':1000}
  for scenario,new_summary,basis in [('no summary',None,None),('new summary without basis','New upstream TLDR',None),('new summary with basis','New grounded summary',new_basis)]:
   with self.subTest(scenario=scenario):
    old=item(summary='Original grounded summary',summary_kind='ai_summary',summary_basis=copy.deepcopy(old_basis),source_ids=['original'],source_names=['Original'],tags=[])
    incoming=item(source_ids=['upstream'],source_names=['Upstream'],tags=[])
    if new_summary:incoming.update(summary=new_summary,summary_kind='upstream_tldr')
    if basis:incoming['summary_basis']=copy.deepcopy(basis)
    state={'a':old};collect.merge(state,[incoming]);current=state['a']
    if new_summary is None:
     self.assertEqual(current['summary'],'Original grounded summary');self.assertEqual(current['summary_basis'],old_basis);self.assertEqual(current['summary_kind'],'ai_summary')
    elif basis is None:
     self.assertEqual(current['summary'],new_summary);self.assertNotIn('summary_basis',current)
    else:
     self.assertEqual(current['summary'],new_summary);self.assertEqual(current['summary_basis'],new_basis)
 def test_existing_archive_accepts_legacy_provenance(self):
  payload={'schema_version':2,'items':[{'id':'a','summary_basis':{'kind':'bohr_knowledge_graph','url':'https://doi.org/10.1038/old','sha256':'a'*64,'chars':800}}],'taxonomy':{'topics':[]}}
  validate_archive(payload)
if __name__=='__main__':unittest.main()
