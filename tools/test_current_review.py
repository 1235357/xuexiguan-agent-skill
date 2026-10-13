"""Source-bound additive interpretation routing, isolated fault injection."""
import copy,hashlib,importlib.util,json,tempfile,unittest,sys
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];SKILL=ROOT/'skills/read-xuexiguan'
sys.path.insert(0,str(SKILL/'scripts'))
import study
class CurrentReview(unittest.TestCase):
 def test_only_listed_derived_fields_change_and_originals_stay_exact(self):
  report=json.loads((SKILL/'references/current-review/report.json').read_bytes())
  for c in report['changes']:
   old=json.loads((SKILL/c['base_data_path']).read_bytes());new=json.loads((SKILL/c['new_data_path']).read_bytes())
   restored=copy.deepcopy(new);restored.pop('current_interpretation_review')
   for p in c['patches']:
    parts=p['pointer'].split('/')[1:];node=restored
    for key in parts[:-1]:node=node[int(key)] if isinstance(node,list) else node[key]
    key=parts[-1];self.assertEqual(node[key],p['after']);node[key]=p['before']
   self.assertEqual(restored,old)
   self.assertEqual([s['original_text'] for s in new['segments']],[s['original_text'] for s in old['segments']])
   rendered=(SKILL/c['new_text_path']).read_bytes().decode()
   for seg in new['segments']:
    self.assertIn(seg['original_text'],rendered);self.assertIn(seg['explanation'],rendered)
 def test_current_and_prior_routes(self):
  self.assertEqual(study.selected_study_index(),'references/current-review/study-index.json')
  self.assertEqual(study.selected_study_index(True),'references/study-index.json')
  index=json.loads((SKILL/study.selected_study_index()).read_bytes())
  self.assertEqual(len(index['units']),37)
  for row in index['units']:
   data=json.loads((SKILL/row['data_path']).read_bytes())
   expected=(SKILL/f"references/proofread/units/{row['unit_id']}.md").read_bytes().decode()
   self.assertEqual(''.join(x['original_text'] for x in data['segments']),expected)
 def test_hash_and_status_fail_closed(self):
  original=study.load_json
  for key,value in [('complete',False),('study_index_sha256','0'*64),('base_study_index','references/study-index.json'),('report_sha256','f'*64)]:
   def changed(path):
    data=original(path)
    if str(path).endswith('current-review/active.json'):data[key]=value
    return data
   with self.subTest(key=key),patch.object(study,'load_json',side_effect=changed):
    with self.assertRaises(ValueError):study.selected_study_index()
 def test_no_cli_entry_and_figure_override(self):
  active=json.loads((SKILL/'references/current-review/active.json').read_bytes())
  for key in ('base_study_index','study_index','report'):
   self.assertEqual(hashlib.sha256((SKILL/active[key]).read_bytes()).hexdigest(),active[key+'_sha256'])
  f=json.loads((SKILL/'references/current-review/figure-overrides.json').read_bytes())['figures'][0]
  self.assertEqual(hashlib.sha256((SKILL/f['path']).read_bytes()).hexdigest(),f['sha256'])
  self.assertIn('输出c',f['supersedes']['before']);self.assertIn('a、b、e',f['observation'])
if __name__=='__main__':unittest.main()
