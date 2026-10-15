"""Hermetic synthetic packaging fixtures only; no private archive or live network."""
import copy,io,json,stat,struct,subprocess,sys,tempfile,unittest,zipfile,zlib
from pathlib import Path
from unittest.mock import patch
import build_whole_book_distribution as d


def fixture(root):
    plugin={'$schema':d.SCHEMA,'name':d.PLUGIN_NAME,'version':'2.0.4','description':'SYNTHETIC TEST ONLY'}
    content={'SKILL.md':b'---\nname: read-xuexiguan\ndescription: SYNTHETIC TEST ONLY\n---\n',
             'references/fixture.txt':b'SYNTHETIC; NOT BOOK CONTENT'}
    manifest={'schema':'single-root-skill-release/1','root':d.SKILL,'kind':'cloud-skill','version':'2.0.4','source_commit':d.SOURCE_COMMIT,
              'files':[{'path':p,'size':len(v),'sha256':d.digest(v)} for p,v in content.items()]}
    content['release-manifest.json']=json.dumps(manifest).encode()
    overlays={'plugin.json':json.dumps(plugin).encode(),'.codex-plugin/plugin.json':json.dumps(plugin).encode(),
              d.PREFIX+'references/SCOPE.md':b'SYNTHETIC TEST SCOPE'}
    source=root/'synthetic.zip'
    write_source(source,content)
    lock={'schema':'xuexiguan-official-source/1','repository':'1235357/xuexiguan-agent-skill','repository_id':1412664558,
          'release_tag':'v2.0.4','asset_id':638105125,'asset_name':'read-xuexiguan-v2.0.4-web.zip','compressed_bytes':source.stat().st_size,
          'sha256':d.digest(source.read_bytes()),'source_commit':d.SOURCE_COMMIT,'corpus_version':'2.0.4','source_root':d.SKILL,
          'source_files':len(content),'source_uncompressed_bytes':sum(map(len,content.values())),'manifest_files':len(manifest['files']),
          'skill_files':len(content)+1,'skill_inventory_algorithm':d.INVENTORY_ALGORITHM,
          'skill_inventory_sha256':d.digest(d.canonical_inventory({**content,'references/SCOPE.md':overlays[d.PREFIX+'references/SCOPE.md']})),
          'overlays':[{'path':p,'size':len(v),'sha256':d.digest(v)} for p,v in overlays.items()]}
    return source,lock,overlays,content


def write_source(path,content):
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED) as z:
        for p,v in content.items():z.writestr(d.SKILL+'/'+p,v)


class WholeBookDistribution(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.source,self.lock,self.overlays,self.content=fixture(self.root)
        self.mock=patch.object(d,'load_contract',return_value=(self.lock,self.overlays));self.mock.start()
        self.addCleanup(self.mock.stop);self.addCleanup(self.temp.cleanup)
    def build(self,target='chatgpt-plugin',directory=None):
        return d.build(self.source,directory or self.root/'out',target)
    def test_source_hash_verified(self):
        self.lock['sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'SHA256'):d.read_source(self.source,self.lock,self.overlays)
    def test_complete_source_file_set(self):
        files=d.read_source(self.source,self.lock,self.overlays)
        self.assertEqual(set(files),{d.PREFIX+p for p in self.content}|set(self.overlays))
    def test_source_manifest_identity(self):
        m=d.parse_json(self.content['release-manifest.json'])
        self.assertEqual(m['source_commit'],d.SOURCE_COMMIT)
    def test_all_fixture_bytes_both_targets(self):
        for target in ('chatgpt-plugin','standalone-skill'):
            report=self.build(target)
            with zipfile.ZipFile(self.root/'out'/report['file']) as z:
                for p,raw in self.content.items():
                    dest=(d.PREFIX if target=='chatgpt-plugin' else d.SKILL+'/')+p
                    self.assertEqual(z.read(dest),raw)
    def test_plugin_identity_preserved(self):
        r=self.build()
        with zipfile.ZipFile(self.root/'out'/r['file']) as z:
            for p in ('plugin.json','.codex-plugin/plugin.json'):
                old=d.parse_json(self.overlays[p]);new=d.parse_json(z.read(p));old['version']='2.0.5';self.assertEqual(old,new)
    def test_source_manifest_not_rewritten(self):
        r=self.build()
        with zipfile.ZipFile(self.root/'out'/r['file']) as z:self.assertEqual(z.read(d.PREFIX+'release-manifest.json'),self.content['release-manifest.json'])
    def test_standalone_rejected_as_plugin(self):
        r=self.build('standalone-skill')
        with self.assertRaisesRegex(ValueError,'plugin_manifest_missing'):d.validate_zip(self.root/'out'/r['file'],'chatgpt-plugin')
    def test_explicit_filenames(self):
        self.assertEqual(self.build()['file'],'xuexiguan-learning-v2.0.5-chatgpt-plugin.zip')
        self.assertEqual(self.build('standalone-skill')['file'],'read-xuexiguan-v2.0.5-standalone-skill.zip')
    def test_effective_level_nine_for_every_member_both_targets(self):
        # ZipInfo inputs do not inherit ZipFile's constructor compresslevel.
        # Observe the real compressor and independently compare raw DEFLATE bytes.
        for target in ('chatgpt-plugin','standalone-skill'):
            with self.subTest(target=target):
                with patch.object(zlib,'compressobj',wraps=zlib.compressobj) as compressor:
                    report=self.build(target)
                archive=self.root/'out'/report['file'];packed=archive.read_bytes()
                with zipfile.ZipFile(archive) as z:
                    self.assertEqual(compressor.call_count,len(z.infolist()))
                    self.assertEqual([call.args[0] for call in compressor.call_args_list],[9]*len(z.infolist()))
                    for member in z.infolist():
                        self.assertEqual(member.compress_type,zipfile.ZIP_DEFLATED)
                        offset=member.header_offset
                        self.assertEqual(packed[offset:offset+4],b'PK\x03\x04')
                        name_len,extra_len=struct.unpack_from('<HH',packed,offset+26)
                        start=offset+30+name_len+extra_len
                        encoder=zlib.compressobj(9,zlib.DEFLATED,-15)
                        expected=encoder.compress(z.read(member))+encoder.flush()
                        self.assertEqual(packed[start:start+member.compress_size],expected,member.filename)
    def test_old_builder_unambiguous_filename(self):
        s=(Path(__file__).parent/'build_text_skill.py').read_text();self.assertIn('-standalone-skill.zip',s);self.assertNotIn('-web.zip',s)
    def test_no_marketplaces(self):
        r=self.build()
        with zipfile.ZipFile(self.root/'out'/r['file']) as z:self.assertFalse(any('marketplace' in p for p in z.namelist()))
    def test_unsafe_paths(self):
        for p in ('../x','/x','C:/x','a\\b','a//b','a/./b','x\0y','.git/config','.agents/plugins/marketplace.json'):
            with self.subTest(p=p),self.assertRaises(ValueError):d.safe_path(p)
    def test_documented_bounds(self):
        for args in ((d.MAX_ZIP+1,1,1,1),(1,d.MAX_TOTAL+1,1,1),(1,1,d.MAX_ENTRIES+1,1),(1,1,1,d.MAX_MEMBER+1)):
            with self.assertRaises(ValueError):d.limits(*args)
    def test_no_false_web_success(self):self.assertFalse(self.build()['hosted_import_tested'])
    def test_existing_outputs_preserved(self):
        r=self.build();p=self.root/'out'/r['file'];before=p.read_bytes()
        with self.assertRaises(ValueError):self.build()
        self.assertEqual(p.read_bytes(),before)
    def test_zip_symlink_refused(self):
        e=zipfile.ZipInfo('x');e.external_attr=(stat.S_IFLNK|0o777)<<16
        with self.assertRaisesRegex(ValueError,'Unsupported'):d.inspect_entries([e])
    def test_zip_normalized_duplicate_refused(self):
        for names in (('A','a'),('é','e\u0301')):
            with self.assertRaisesRegex(ValueError,'collision'):d.inspect_entries([zipfile.ZipInfo(x) for x in names])
    def test_source_missing_refused(self):
        with self.assertRaises(ValueError):d.read_source(self.root/'absent',self.lock,self.overlays)
    def test_unknown_target_refused(self):
        with self.assertRaises(ValueError):self.build('web')


class SourceReaderNegatives(WholeBookDistribution):
    # Inherit setUp only; loader below selects only newly declared methods here.
    def mutate(self,change):
        content=copy.deepcopy(self.content);change(content);write_source(self.source,content)
        lock=copy.deepcopy(self.lock);lock.update(compressed_bytes=self.source.stat().st_size,sha256=d.digest(self.source.read_bytes()),source_files=len(content),source_uncompressed_bytes=sum(map(len,content.values())))
        return d.read_source(self.source,lock,self.overlays)
    def test_source_manifest_wrong_identity(self):
        def change(c):
            m=d.parse_json(c['release-manifest.json']);m['source_commit']='0'*40;c['release-manifest.json']=json.dumps(m).encode()
        with self.assertRaisesRegex(ValueError,'identity'):self.mutate(change)
    def test_duplicate_manifest_rows(self):
        def change(c):
            m=d.parse_json(c['release-manifest.json']);m['files'][1]=m['files'][0];c['release-manifest.json']=json.dumps(m).encode()
        with self.assertRaisesRegex(ValueError,'Duplicate'):self.mutate(change)
    def test_duplicate_json_keys(self):
        with self.assertRaisesRegex(ValueError,'Duplicate'):d.parse_json(b'{"files":[],"files":[]}')
    def test_extra_unlisted_source(self):
        with self.assertRaisesRegex(ValueError,'file-set'):self.mutate(lambda c:c.update({'extra.txt':b'NOT ALLOWED'}))
    def test_missing_listed_source(self):
        with self.assertRaises((ValueError,KeyError)):self.mutate(lambda c:c.pop('references/fixture.txt'))
    def test_manifest_wrong_bytes(self):
        with self.assertRaisesRegex(ValueError,'byte mismatch'):self.mutate(lambda c:c.update({'references/fixture.txt':b'changed'}))
    def test_malformed_manifest(self):
        with self.assertRaises(ValueError):self.mutate(lambda c:c.update({'release-manifest.json':b'not json'}))
    def test_overlay_bytes_and_sets(self):
        for change in ('tamper','missing','extra'):
            o=copy.deepcopy(self.overlays)
            if change=='tamper':o['plugin.json']+=b'x'
            if change=='missing':o.pop('plugin.json')
            if change=='extra':o['extra']=b'x'
            with self.assertRaises(ValueError):d.read_source(self.source,self.lock,o)
    def test_overlay_collision(self):
        with self.assertRaises(ValueError):self.mutate(lambda c:c.update({'references/SCOPE.md':b'collision'}))
    def test_inventory_tamper(self):
        self.lock['skill_inventory_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'inventory'):d.read_source(self.source,self.lock,self.overlays)
    def test_invalid_sizes_and_boolean(self):
        for k in ('source_files','source_uncompressed_bytes','compressed_bytes'):
            lock=copy.deepcopy(self.lock);lock[k]=True
            with self.assertRaises(ValueError):d.validate_lock(lock)
    def test_read_caps(self):
        with self.assertRaisesRegex(ValueError,'cap'):d.bounded_member(io.BytesIO(b'1234'),3)
        with self.assertRaisesRegex(ValueError,'Short'):d.bounded_member(io.BytesIO(b'12'),3)
    def test_member_metadata_rejections(self):
        for kind in ('directory','fifo','encrypted','compression','too-large'):
            e=zipfile.ZipInfo('x')
            if kind=='directory':e=zipfile.ZipInfo('x/')
            if kind=='fifo':e.external_attr=(stat.S_IFIFO|0o600)<<16
            if kind=='encrypted':e.flag_bits=1
            if kind=='compression':e.compress_type=99
            if kind=='too-large':e.file_size=d.MAX_MEMBER+1
            with self.assertRaises(ValueError):d.inspect_entries([e])
    def test_wrong_root(self):
        with zipfile.ZipFile(self.source,'w') as z:
            for p,v in self.content.items():z.writestr('WRONG/'+p,v)
        self.lock.update(sha256=d.digest(self.source.read_bytes()),compressed_bytes=self.source.stat().st_size)
        with self.assertRaisesRegex(ValueError,'root'):d.read_source(self.source,self.lock,self.overlays)
    def test_output_symlink_refused(self):
        (self.root/'link').symlink_to(self.root,target_is_directory=True)
        with self.assertRaisesRegex(ValueError,'symlink'):self.build(directory=self.root/'link')
    def test_canonical_inventory_exact_serialization(self):
        data={'é':b'x','z':b''}
        expected=(json.dumps([['z',0,d.digest(b'')],['é',1,d.digest(b'x')]],ensure_ascii=False,separators=(',',':'))+'\n').encode()
        self.assertEqual(d.canonical_inventory(data),expected)
    def test_same_runtime_repeat_builds(self):
        a=self.build(directory=self.root/'a');b=self.build(directory=self.root/'b');self.assertEqual(a['sha256'],b['sha256'])
    def test_production_cli_no_fixture_overrides(self):
        script=Path(d.__file__)
        for option in ('--fixture','--source-sha256','--source-url','--overlay','--source-hosted-archive'):
            r=subprocess.run([sys.executable,str(script),'--official-skill-archive',str(self.source),'--output',str(self.root/'out'),'--target','chatgpt-plugin',option,'x'],capture_output=True,text=True)
            self.assertNotEqual(r.returncode,0);self.assertNotIn('all_skill_bytes_preserved',r.stdout)
    def test_compressed_size_and_count_totals(self):
        for name in ('compressed_bytes','source_files','source_uncompressed_bytes'):
            lock=copy.deepcopy(self.lock);lock[name]+=1
            with self.assertRaises(ValueError):d.read_source(self.source,lock,self.overlays)
    def test_wrong_source_version_kind_and_schema(self):
        for field in ('version','kind','schema'):
            def change(c):
                m=d.parse_json(c['release-manifest.json']);m[field]='wrong';c['release-manifest.json']=json.dumps(m).encode()
            with self.assertRaises(ValueError):self.mutate(change)
    def test_wrong_manifest_size_and_hash(self):
        for field in ('size','sha256'):
            def change(c):
                m=d.parse_json(c['release-manifest.json']);m['files'][0][field]=False if field=='size' else '0'*64;c['release-manifest.json']=json.dumps(m).encode()
            with self.assertRaises(ValueError):self.mutate(change)
    def test_wrong_canonical_plugin_identity(self):
        o=copy.deepcopy(self.overlays);m=d.parse_json(o['plugin.json']);m['name']='wrong';o['plugin.json']=json.dumps(m).encode()
        lock=copy.deepcopy(self.lock)
        for row in lock['overlays']:
            if row['path']=='plugin.json':row.update(size=len(o['plugin.json']),sha256=d.digest(o['plugin.json']))
        with self.assertRaisesRegex(ValueError,'identity'):d.read_source(self.source,lock,o)
    def test_corrupt_zip_crc(self):
        # Uncompressed isolated fixture allows a targeted data byte mutation.
        with zipfile.ZipFile(self.source,'w',compression=zipfile.ZIP_STORED) as z:
            for p,v in self.content.items():z.writestr(d.SKILL+'/'+p,v)
        raw=self.source.read_bytes();old=b'SYNTHETIC; NOT BOOK CONTENT';self.assertIn(old,raw)
        raw=raw.replace(old,b'ZYNTHETIC; NOT BOOK CONTENT',1);self.source.write_bytes(raw)
        self.lock.update(sha256=d.digest(raw),compressed_bytes=len(raw))
        with self.assertRaises(zipfile.BadZipFile):d.read_source(self.source,self.lock,self.overlays)
    def test_lock_unknown_identity(self):
        for field in ('schema','repository','repository_id','source_commit','source_root','skill_inventory_algorithm'):
            lock=copy.deepcopy(self.lock);lock[field]='wrong'
            with self.assertRaises(ValueError):d.validate_lock(lock)
    def test_source_filesystem_symlink(self):
        p=self.root/'link.zip';p.symlink_to(self.source)
        with self.assertRaises(ValueError):d.read_source(p,self.lock,self.overlays)
    def test_production_cli_missing_source(self):
        r=subprocess.run([sys.executable,d.__file__,'--official-skill-archive',str(self.root/'absent'),'--output',str(self.root/'out'),'--target','chatgpt-plugin'],capture_output=True,text=True)
        self.assertNotEqual(r.returncode,0);self.assertNotIn('all_skill_bytes_preserved',r.stdout)


def load_tests(loader,tests,pattern):
    suite=loader.loadTestsFromTestCase(WholeBookDistribution)
    for name in SourceReaderNegatives.__dict__:
        if name.startswith('test_'):suite.addTest(SourceReaderNegatives(name))
    return suite
if __name__=='__main__':unittest.main()
