#!/usr/bin/env python3
"""Bounded regression for single whole-book text distribution, no external calls."""
import gzip,hashlib,json,tempfile,unittest,zipfile,re,posixpath
from urllib.parse import unquote
from pathlib import Path
from build_text_skill import ROOT,text_entries,BUDGET,STORED_BUDGET
from build_cloud_skills import load
from build_release import write_archive,verify_archive
class WholeBookText(unittest.TestCase):
    def test_complete_text_and_history_preserved(self):
        entries,scope=text_entries(ROOT,{})
        by={e['path']:e for e in entries}
        self.assertEqual(len(by),len(entries))
        self.assertFalse(any(e.get('encoding')=='gzip' or e['path'].endswith('.gz') for e in entries))
        self.assertEqual(scope['skill_name'],'read-xuexiguan')
        self.assertEqual(scope['complete_text_in_every_package']['units'],37)
        self.assertFalse(scope['full_original_canonical_release'])
        self.assertEqual(scope['original_visual_scope']['scan_files'],[])
        source=ROOT/'skills/read-xuexiguan'
        for entry in entries:
            if 'source_relative' in entry:
                original=(ROOT/entry['source_relative']).read_bytes()
                actual=entry['source'].read_bytes() if 'source' in entry else entry['data']
                if entry.get('encoding')=='gzip':actual=gzip.decompress(actual)
                self.assertEqual(actual,original,entry['path'])
        # Every reference/script source survives, aside from documented adapters.
        sources={e.get('source_relative') for e in entries}
        for folder in ('references','scripts'):
            for path in (source/folder).rglob('*'):
                if path.is_file() and '__pycache__' not in path.parts and path.suffix.lower() != '.png':
                    self.assertIn(str(path.relative_to(ROOT)),sources,str(path))
        catalog=load(source/'references/catalog.json')
        for page in catalog['pages']:self.assertNotIn(page['scan_path'],by)
        for figure in catalog['figures']:self.assertNotIn(figure['path'],by)
        self.assertEqual(scope['original_visual_scope']['figure_ids'],[])
        self.assertEqual(scope['remote_original_image_count'],85)
        self.assertFalse(any(p.endswith('.png') for p in by))
        images=json.loads(by['references/remote-original-images.json']['data'])['images']
        self.assertEqual(len(images),85)
        for image in images:
            self.assertFalse(image['available_in_this_package'])
            self.assertNotIn(image['source_path'],by)
            raw=(source/image['source_path']).read_bytes()
            self.assertEqual(image['sha256'],hashlib.sha256(raw).hexdigest())
            self.assertEqual(image['bytes'],len(raw))
        for unit in catalog['units']:
            for suffix in (f"references/study/{unit['id']}.md",f"references/study-evidence/{unit['id']}.json"):
                self.assertTrue(suffix in by or suffix+'.gz' in by)
        with tempfile.TemporaryDirectory() as temp:
            archive=Path(temp)/'text.zip'
            row=write_archive(archive,'read-xuexiguan',entries,{'kind':'cloud-skill','max_uncompressed_bytes':STORED_BUDGET})
            self.assertLess(row['size'],BUDGET)
            self.assertLess(row['uncompressed_bytes'],STORED_BUDGET)
            verify_archive(archive,root=ROOT)
    def test_default_guidance_and_scope(self):
        entries,scope=text_entries(ROOT,{})
        text=next(e['data'].decode() for e in entries if e['path']=='SKILL.md')
        for phrase in ('name: read-xuexiguan\n','每轮默认','不保证平台每轮自动加载','350页','37单元','证据缺失','没有gzip-only依赖'):
            self.assertIn(phrase,text)
        self.assertFalse(scope['hosted_import_tested'])
    def test_direct_navigation_all_links_resolve(self):
        entries,scope=text_entries(ROOT,{})
        by={e['path']:e for e in entries}
        text=by['references/web-reading-index.md']['data'].decode()
        targets=[]
        for target in re.findall(r'\]\(([^)]+)\)',text):
            if target.startswith('https://'):
                self.assertIn('/blob/1a0539074976ff75f8f0c271d33b6c5d02f6d9f3/',target)
                continue
            path=posixpath.normpath('references/'+unquote(target))
            self.assertIn(path,by,path)
            targets.append(path)
        self.assertEqual(len([p for p in targets if p.endswith('.png')]),0)
        self.assertEqual(text.count('[私有原PNG]'),83)
        self.assertEqual(len([p for p in targets if p.startswith('references/proofread/units/')]),37)
        self.assertIn('references/current-review/study/23.md',targets)
        self.assertIn('references/current-review/study/25.md',targets)
        self.assertNotIn('obsidian://',text)
if __name__=='__main__':unittest.main()
