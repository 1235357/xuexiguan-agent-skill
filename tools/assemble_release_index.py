#!/usr/bin/env python3
"""Combine verified full/plugin and Cloud packages into an explicit Release index."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

def digest(path):
 h=hashlib.sha256()
 with path.open('rb') as stream:
  for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
 return h.hexdigest()

def save(path,data):
 temp=path.with_suffix(path.suffix+'.partial');temp.write_bytes(data);temp.replace(path)

def assemble(directory):
 directory=directory.resolve()
 full=json.loads((directory/'release-assets.json').read_bytes())
 cloud=json.loads((directory/'cloud-release-assets.json').read_bytes())
 if full.get('schema')=='book-release-assets/1':
  raise ValueError('Index is already assembled; build into a fresh output directory to avoid stale or omitted assets')
 openai_path=directory/'openai-plugin-assets.json'
 openai=json.loads(openai_path.read_bytes()) if openai_path.is_file() else None
 packages=full['assets']+cloud['packages']
 if len(full['assets'])!=2 or len(cloud['packages'])!=37 or len({r['file'] for r in packages})!=39:
  raise ValueError('Expected exactly two canonical and 37 Cloud ZIP packages')
 if openai:
  if openai.get('source_commit')!=cloud['source_commit'] or len(openai.get('packages',[]))!=37:raise ValueError('OpenAI plugin collection differs')
  packages+=openai['packages']
 commits=set()
 for row in packages:
  path=directory/row['file']
  if path.parent!=directory or path.is_symlink() or not path.is_file():raise ValueError('Unsafe package path')
  if path.stat().st_size!=row['size'] or digest(path)!=row['sha256']:raise ValueError('Package changed after source validation: '+path.name)
  with zipfile.ZipFile(path) as archive:
   manifests=[n for n in archive.namelist() if n.endswith('/release-manifest.json')]
   if len(manifests)!=1:raise ValueError('Package has no unique source manifest')
   manifest=json.loads(archive.read(manifests[0]));commits.add(manifest['source_commit'])
   if manifest['kind']=='cloud-skill' and sum(i.file_size for i in archive.infolist())>=29_000_000:
    raise ValueError('Cloud package exceeds uncompressed budget')
 if commits!={cloud['source_commit']}:raise ValueError('Release packages differ in source checkpoint')
 cloud_meta=directory/'cloud-release-assets.json'
 metadata={'file':cloud_meta.name,'kind':'cloud-collection-metadata','size':cloud_meta.stat().st_size,'sha256':digest(cloud_meta)}
 index={'schema':'book-release-assets/1','source_commit':cloud['source_commit'],
  'version':cloud['version'],'canonical_packages':2,'cloud_packages':37,
  'total_zip_packages':len(packages),'openai_plugin_packages':37 if openai else 0,'complete_original_delivery_in':'*-skill-full.zip and *-plugin.zip',
  'cloud_scope':'Every Cloud Skill contains complete book text and interpretations. The 37-pack collection covers all 350 scan PNGs and 83 figure PNGs; PDF/archive/font/plugin binaries remain in the canonical complete packages.',
  'all_original_scans_covered_once':cloud['all_original_scans_covered_once'],
  'all_original_figure_crops_covered_once':cloud['all_original_figure_crops_covered_once'],
  'maximum_cloud_uncompressed_bytes':cloud['maximum_actual_uncompressed_bytes'],
  'acceptance_evidence':cloud['acceptance_evidence'],'assets':packages+[metadata],
  'hosted_import_tested':False,'semantic_truth_certified':False}
 if openai:
  index['assets'].append({'file':openai_path.name,'kind':'openai-collection-metadata','size':openai_path.stat().st_size,'sha256':digest(openai_path)})
 save(directory/'release-assets.json',(json.dumps(index,ensure_ascii=False,indent=2)+'\n').encode())
 save(directory/'SHA256SUMS.txt',''.join(f"{r['sha256']}  {r['file']}\n" for r in index['assets']).encode())
 return index

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--assets-dir',type=Path,required=True);a=p.parse_args()
 result=assemble(a.assets_dir)
 print(json.dumps({k:v for k,v in result.items() if k not in ('assets','acceptance_evidence')},ensure_ascii=False,indent=2))
