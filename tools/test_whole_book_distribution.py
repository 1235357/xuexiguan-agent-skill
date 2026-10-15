"""Hermetic SYNTHETIC structural fixtures only; not real-book acceptance.

No private archive, external path, network, or corpus script is needed.
Run verify_whole_book_integration.py separately for real-corpus validation.
"""
import hashlib,io,json,os,stat,tarfile,tempfile,unittest,zipfile
from pathlib import Path
from unittest.mock import patch
import build_whole_book_distribution as d

def synthetic_source(path):
    """Tiny fabricated test data, NEVER a distributable book or evidence of reading."""
    plugin={'$schema':d.SCHEMA,'name':d.PLUGIN_NAME,'version':'2.0.4','description':'SYNTHETIC TEST FIXTURE ONLY'}
    content={'SKILL.md':b'---\nname: read-xuexiguan\ndescription: SYNTHETIC TEST FIXTURE ONLY\n---\nNo book text.\n'}
    units=[]
    for n in range(37):
        text=f'references/fixture-unit-{n}.txt';annotation=f'references/fixture-annotation-{n}.txt'
        content[text]=f'SYNTHETIC UNIT {n}; NO BOOK CONTENT'.encode()
        content[annotation]=b'SYNTHETIC ANNOTATION; NO BOOK CONTENT'
        units.append({'text_path':text,'annotation_path':annotation})
    content['references/proofread/catalog.json']=json.dumps({'fixture_only':True,'units':units,'pages':[{'fixture_page':n} for n in range(350)]}).encode()
    manifest={'fixture_only':True,'version':'2.0.4','source_commit':d.SOURCE_COMMIT,'files':[{'path':p,'size':len(v),'sha256':d.digest(v)} for p,v in content.items()]}
    content['release-manifest.json']=json.dumps(manifest).encode()
    files={d.PREFIX+p:v for p,v in content.items()}
    files.update({'plugin.json':json.dumps(plugin).encode(),'.codex-plugin/plugin.json':json.dumps(plugin).encode()})
    with tarfile.open(path,'w:gz') as t:
        for p,v in files.items():
            i=tarfile.TarInfo(p);i.size=len(v);i.mode=0o644;t.addfile(i,io.BytesIO(v))
    return d.digest(path.read_bytes())

class WholeBookDistribution(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)
        cls.source=cls.root/'synthetic-fixture-only.tar.gz'
        cls.sha=synthetic_source(cls.source)
        cls.files,cls.modes=d.read_source(cls.source,cls.sha)
        cls.reports={}
        for target in ('chatgpt-plugin','standalone-skill'):
            cls.reports[target]=d.build(cls.source,cls.sha,cls.root,target)
    @classmethod
    def tearDownClass(cls):cls.temp.cleanup()
    def test_source_hash_verified(self):
        with self.assertRaisesRegex(ValueError,'SHA256 differs'):d.read_source(self.source,'0'*64)
    def test_complete_source_file_set(self):
        self.assertEqual(len(self.files),79)
        self.assertEqual(len([p for p in self.files if p.startswith(d.PREFIX)]),77)
    def test_fixture_catalog_shape(self):
        cat=json.loads(self.files[d.PREFIX+'references/proofread/catalog.json'])
        self.assertEqual(len(cat['units']),37);self.assertEqual(len(cat['pages']),350)
        for unit in cat['units']:
            self.assertIn(d.PREFIX+unit['text_path'],self.files)
            self.assertIn(d.PREFIX+unit['annotation_path'],self.files)
    def test_all_fixture_bytes_both_targets(self):
        for target,report in self.reports.items():
            with zipfile.ZipFile(self.root/report['file']) as z:
                for p,raw in self.files.items():
                    if p.startswith(d.PREFIX):
                        dest=p if target=='chatgpt-plugin' else d.SKILL+'/'+p[len(d.PREFIX):]
                        self.assertEqual(hashlib.sha256(z.read(dest)).digest(),hashlib.sha256(raw).digest(),p)
    def test_plugin_identity_preserved(self):
        with zipfile.ZipFile(self.root/self.reports['chatgpt-plugin']['file']) as z:
            for name in ('plugin.json','.codex-plugin/plugin.json'):
                old=json.loads(self.files[name]);new=json.loads(z.read(name))
                self.assertEqual(new['name'],d.PLUGIN_NAME);self.assertEqual(new.pop('version'),'2.0.5')
                old.pop('version');self.assertEqual(new,old)
    def test_source_manifest_not_rewritten(self):
        with zipfile.ZipFile(self.root/self.reports['chatgpt-plugin']['file']) as z:
            m=json.loads(z.read(d.PREFIX+'release-manifest.json'))
            self.assertEqual(m['version'],'2.0.4');self.assertEqual(m['source_commit'],d.SOURCE_COMMIT)
    def test_standalone_rejected_as_plugin(self):
        with self.assertRaisesRegex(ValueError,'plugin_manifest_missing'):
            d.validate_zip(self.root/self.reports['standalone-skill']['file'],'chatgpt-plugin')
    def test_explicit_filenames(self):
        self.assertEqual(self.reports['chatgpt-plugin']['file'],'xuexiguan-learning-v2.0.5-chatgpt-plugin.zip')
        self.assertEqual(self.reports['standalone-skill']['file'],'read-xuexiguan-v2.0.5-standalone-skill.zip')
    def test_old_builder_unambiguous_filename(self):
        text=(Path(__file__).parent/'build_text_skill.py').read_text()
        self.assertIn('-standalone-skill.zip',text);self.assertNotIn('-web.zip',text)
    def test_no_marketplaces(self):
        for report in self.reports.values():
            with zipfile.ZipFile(self.root/report['file']) as z:self.assertFalse(any('marketplace' in p for p in z.namelist()))
    def test_unsafe_paths(self):
        for path in ('../x','/x','C:/x','a\\b','a//b','a/./b','x\0y','.git/config','.agents/plugins/marketplace.json'):
            with self.subTest(path=path),self.assertRaises(ValueError):d.safe_path(path)
    def test_documented_bounds(self):
        for args in ((d.MAX_ZIP+1,1,1,1),(1,d.MAX_TOTAL+1,1,1),(1,1,d.MAX_ENTRIES+1,1),(1,1,1,d.MAX_MEMBER+1)):
            with self.assertRaises(ValueError):d.limits(*args)
    def test_no_false_web_success(self):
        for r in self.reports.values():
            self.assertFalse(r['hosted_import_tested']);self.assertFalse(r['new_plugin_created'])
            self.assertIn('also failed',r['known_limitation'])
    def test_existing_outputs_preserved(self):
        p=self.root/self.reports['chatgpt-plugin']['file'];before=p.read_bytes()
        with self.assertRaisesRegex(ValueError,'Existing output preserved'):d.build(self.source,self.sha,self.root,'chatgpt-plugin')
        self.assertEqual(p.read_bytes(),before)
    def bad_zip(self,entries):
        p=self.root/'bad.zip'
        with zipfile.ZipFile(p,'w') as z:
            for name,raw,mode in entries:
                i=zipfile.ZipInfo(name);i.create_system=3;i.external_attr=mode<<16;z.writestr(i,raw)
        return p
    def test_zip_symlink_refused(self):
        p=self.bad_zip([('x',b'target',stat.S_IFLNK|0o777)])
        with self.assertRaisesRegex(ValueError,'Unsupported ZIP member'):d.validate_zip(p,'chatgpt-plugin')
    def test_zip_normalized_duplicate_refused(self):
        p=self.bad_zip([('A',b'1',stat.S_IFREG|0o644),('a',b'2',stat.S_IFREG|0o644)])
        with self.assertRaisesRegex(ValueError,'collision'):d.validate_zip(p,'chatgpt-plugin')
    def test_source_link_refused(self):
        p=self.root/'bad.tar.gz'
        with tarfile.open(p,'w:gz') as t:
            i=tarfile.TarInfo('link');i.type=tarfile.SYMTYPE;i.linkname='elsewhere';t.addfile(i)
        with self.assertRaisesRegex(ValueError,'Links or special'):d.read_source(p,d.digest(p.read_bytes()))
    def test_unknown_target_refused(self):
        with self.assertRaisesRegex(ValueError,'Unknown'):d.build(self.source,self.sha,self.root,'web')

if __name__=='__main__':unittest.main()
