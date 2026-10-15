#!/usr/bin/env python3
"""Offline, locked official Skill ZIP + tracked overlays; never execute corpus code."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path
import re
import stat
import unicodedata
import zipfile

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json'
SOURCE_COMMIT = 'ca289e1389f6b5e70e8e43bb0d29e91e78887730'
PLUGIN_NAME = 'xuexiguan-learning-github-bridge'
SKILL = 'read-xuexiguan'
PREFIX = 'skills/' + SKILL + '/'
OVERLAY_PATHS = {'plugin.json', '.codex-plugin/plugin.json', PREFIX+'references/SCOPE.md'}
MAX_ZIP, MAX_TOTAL, MAX_MEMBER, MAX_ENTRIES = 100_000_000, 512*1024**2, 100*1024**2, 5000
INVENTORY_ALGORITHM = 'json-utf8-pathbytes-sort-rows-path-size-sha256-lf/1'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result


def parse_json(raw):
    return json.loads(raw.decode('utf-8'), object_pairs_hook=no_duplicate_keys)


def safe_path(name):
    if not isinstance(name, str):
        raise ValueError('Path must be text')
    parts = name.split('/')
    if not name or name.startswith('/') or any(p in ('', '.', '..') for p in parts) or '\\' in name or re.match(r'^[A-Za-z]:', name) or '\0' in name:
        raise ValueError('Unsafe archive path')
    if 'marketplace.json' in parts or '.git' in parts:
        raise ValueError('Marketplaces and Git metadata refused')
    return unicodedata.normalize('NFC', name).casefold()


def limits(size, total, count, largest):
    if size > MAX_ZIP or total > MAX_TOTAL or count > MAX_ENTRIES or largest > MAX_MEMBER:
        raise ValueError('Documented plugin archive bound exceeded')


def regular_path(path):
    for part in (path, *path.parents):
        if part.is_symlink():
            raise ValueError('Symlink filesystem path refused')
    if not path.is_file():
        raise ValueError('Missing regular input')


def canonical_inventory(skill_files):
    rows = [[p, len(raw), digest(raw)] for p, raw in skill_files.items()]
    rows.sort(key=lambda row: row[0].encode('utf-8'))
    return (json.dumps(rows, ensure_ascii=False, separators=(',', ':'))+'\n').encode('utf-8')


def validate_lock(lock):
    expected = {'schema':'xuexiguan-official-source/1', 'repository':'1235357/xuexiguan-agent-skill',
                'repository_id':1412664558, 'release_tag':'v2.0.4', 'source_commit':SOURCE_COMMIT,
                'corpus_version':'2.0.4', 'source_root':SKILL, 'skill_inventory_algorithm':INVENTORY_ALGORITHM}
    if any(lock.get(k) != v for k,v in expected.items()):
        raise ValueError('Source lock identity differs')
    for name in ('asset_id','compressed_bytes','source_files','source_uncompressed_bytes','manifest_files','skill_files'):
        if type(lock.get(name)) is not int or lock[name] <= 0:
            raise ValueError('Invalid lock size or count')
    for name in ('sha256','skill_inventory_sha256'):
        if not isinstance(lock.get(name), str) or not re.fullmatch('[0-9a-f]{64}',lock[name]):
            raise ValueError('Invalid lock digest')
    rows=lock.get('overlays')
    if not isinstance(rows,list) or len(rows)!=3 or {x.get('path') for x in rows} != OVERLAY_PATHS:
        raise ValueError('Overlay lock differs')
    for row in rows:
        safe_path(row['path'])
        if type(row.get('size')) is not int or row['size']<=0 or not re.fullmatch('[0-9a-f]{64}',row.get('sha256','')):
            raise ValueError('Invalid overlay lock')
    limits(lock['compressed_bytes'],lock['source_uncompressed_bytes'],lock['source_files'],0)


def load_contract():
    path=ROOT/'packaging/source-lock.json'
    regular_path(path)
    if path.stat().st_size > 65536:
        raise ValueError('Source lock too large')
    lock=parse_json(path.read_bytes());validate_lock(lock)
    base=ROOT/'packaging/chatgpt-overlay'
    actual=set()
    for path in base.rglob('*'):
        if path.is_symlink():raise ValueError('Overlay symlink refused')
        if path.is_file():actual.add(path.relative_to(base).as_posix())
    if actual != OVERLAY_PATHS:raise ValueError('Unexpected or missing overlay file')
    overlays={}
    for row in lock['overlays']:
        path=base/row['path'];regular_path(path)
        if path.stat().st_size != row['size']:raise ValueError('Overlay size differs')
        raw=path.read_bytes()
        if digest(raw)!=row['sha256']:raise ValueError('Overlay hash differs')
        overlays[row['path']]=raw
    return lock,overlays


def inspect_entries(entries):
    limits(0,sum(e.file_size for e in entries),len(entries),max((e.file_size for e in entries),default=0))
    seen=set()
    for e in entries:
        key=safe_path(e.filename)
        if key in seen:raise ValueError('Normalized ZIP path collision')
        seen.add(key)
        mode=stat.S_IFMT(e.external_attr>>16)
        if e.is_dir() or mode not in (0,stat.S_IFREG) or e.flag_bits&1 or e.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED):
            raise ValueError('Unsupported ZIP member')


def bounded_member(stream, size):
    parts=[];remaining=size
    while True:
        chunk=stream.read(min(65536,remaining+1))
        if not chunk:break
        if len(chunk)>remaining:raise ValueError('Actual member read cap exceeded')
        parts.append(chunk);remaining-=len(chunk)
    if remaining:raise ValueError('Short member read')
    return b''.join(parts)


def read_source(path, lock, overlays):
    validate_lock(lock);regular_path(path)
    if path.stat().st_size!=lock['compressed_bytes']:raise ValueError('Source ZIP length differs')
    if digest(path.read_bytes())!=lock['sha256']:raise ValueError('Source ZIP SHA256 differs')
    raw_files={}
    with zipfile.ZipFile(path) as z:
        entries=z.infolist();inspect_entries(entries)
        if len(entries)!=lock['source_files'] or sum(e.file_size for e in entries)!=lock['source_uncompressed_bytes']:
            raise ValueError('Source ZIP count or total differs')
        for e in entries:
            if not e.filename.startswith(SKILL+'/'):raise ValueError('Source ZIP root differs')
            rel=e.filename[len(SKILL)+1:];safe_path(rel)
            with z.open(e) as stream:raw_files[rel]=bounded_member(stream,e.file_size)
        if z.testzip():raise ValueError('ZIP CRC mismatch')
    manifest=parse_json(raw_files['release-manifest.json'])
    if any(manifest.get(k)!=v for k,v in {'schema':'single-root-skill-release/1','root':SKILL,'kind':'cloud-skill','version':'2.0.4','source_commit':SOURCE_COMMIT}.items()):
        raise ValueError('Corpus source identity differs')
    rows=manifest.get('files')
    if not isinstance(rows,list) or len(rows)!=lock['manifest_files']:raise ValueError('Source manifest count differs')
    listed=set()
    for row in rows:
        p=row['path'];safe_path(p)
        if p in listed:raise ValueError('Duplicate source manifest row')
        listed.add(p)
        if type(row.get('size')) is not int or row['size']<0:raise ValueError('Invalid manifest size')
        raw=raw_files[p]
        if len(raw)!=row['size'] or digest(raw)!=row['sha256']:raise ValueError('Source manifest byte mismatch')
    if set(raw_files)!=listed|{'release-manifest.json'}:raise ValueError('Source manifest file-set mismatch')
    files={PREFIX+p:raw for p,raw in raw_files.items()}
    if set(overlays)!=OVERLAY_PATHS:raise ValueError('Overlay input set differs')
    for row in lock['overlays']:
        p=row['path'];raw=overlays[p]
        if p in files:raise ValueError('Overlay collision')
        if len(raw)!=row['size'] or digest(raw)!=row['sha256']:raise ValueError('Overlay bytes differ')
        files[p]=raw
    skills={p[len(PREFIX):]:raw for p,raw in files.items() if p.startswith(PREFIX)}
    if len(skills)!=lock['skill_files'] or digest(canonical_inventory(skills))!=lock['skill_inventory_sha256']:
        raise ValueError('Complete skill inventory differs')
    if not skills.get('SKILL.md') or len(skills['SKILL.md'])>1024**2:raise ValueError('Missing or oversized Skill entry')
    for p in ('plugin.json','.codex-plugin/plugin.json'):
        plugin=parse_json(files[p])
        if plugin.get('name')!=PLUGIN_NAME or plugin.get('version')!='2.0.4':raise ValueError('Canonical plugin identity differs')
    if parse_json(files['plugin.json']).get('$schema')!=SCHEMA:raise ValueError('Plugin schema differs')
    return files


def validate_zip(path, target):
    with zipfile.ZipFile(path) as z:
        entries=z.infolist();limits(path.stat().st_size,0,0,0);inspect_entries(entries)
        if target=='chatgpt-plugin':
            if 'plugin.json' not in z.namelist():raise ValueError('plugin_manifest_missing')
            plugin=parse_json(z.read('plugin.json'))
            if plugin.get('$schema')!=SCHEMA or plugin.get('name')!=PLUGIN_NAME or PREFIX+'SKILL.md' not in z.namelist():
                raise ValueError('Plugin identity or Skill entry differs')
        elif target=='standalone-skill':
            if SKILL+'/SKILL.md' not in z.namelist() or any(not p.startswith(SKILL+'/') for p in z.namelist()):raise ValueError('Standalone Skill layout differs')
        else:raise ValueError('Unknown distribution target')
        if z.testzip():raise ValueError('ZIP CRC mismatch')
    return {'file_count':len(entries),'uncompressed_bytes':sum(e.file_size for e in entries)}


def build(source, output, target):
    if target not in ('chatgpt-plugin','standalone-skill'):raise ValueError('Unknown distribution target')
    lock,overlays=load_contract();files=read_source(source,lock,overlays)
    payload={p:raw for p,raw in files.items() if p.startswith(PREFIX)}
    if target=='chatgpt-plugin':
        for path in ('plugin.json','.codex-plugin/plugin.json'):
            manifest=parse_json(files[path]);manifest['version']='2.0.5'
            payload[path]=(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n').encode()
        filename='xuexiguan-learning-v2.0.5-chatgpt-plugin.zip'
    else:
        payload={SKILL+'/'+p[len(PREFIX):]:raw for p,raw in payload.items()}
        filename='read-xuexiguan-v2.0.5-standalone-skill.zip'
    for parent in (output,*output.parents):
        if parent.is_symlink():raise ValueError('Output symlink path refused')
    output.mkdir(parents=True,exist_ok=True);archive=output/filename
    if archive.exists() or archive.is_symlink():raise ValueError('Existing output preserved')
    partial=output/(filename+'.partial');owned=False
    try:
        with partial.open('xb') as stream:
            owned=True
            with zipfile.ZipFile(stream,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as z:
                for p in sorted(payload,key=lambda x:x.encode('utf-8')):
                    info=zipfile.ZipInfo(p,(2026,10,15,0,0,0));info.create_system=3
                    info.compress_type=zipfile.ZIP_DEFLATED;info.external_attr=(stat.S_IFREG|0o644)<<16
                    z.writestr(info,payload[p],compresslevel=9)
        checked=validate_zip(partial,target)
        with zipfile.ZipFile(partial) as z:
            if set(z.namelist())!=set(payload) or any(z.read(p)!=raw for p,raw in payload.items()):raise ValueError('Output readback differs')
        if archive.exists() or archive.is_symlink():raise ValueError('Output appeared during build')
        # Hard-link creation is exclusive: never overwrite an intervening file.
        import os
        os.link(partial,archive);partial.unlink();owned=False
    finally:
        if owned:partial.unlink(missing_ok=True)
    return {'file':filename,'sha256':digest(archive.read_bytes()),'compressed_bytes':archive.stat().st_size,**checked,
            'source_asset_sha256':lock['sha256'],'corpus_source_commit':SOURCE_COMMIT,'corpus_version':'2.0.4',
            'distribution_version':'2.0.5','target':target,'all_skill_bytes_preserved':True,
            'canonical_plugin_name':PLUGIN_NAME,'hosted_import_tested':False,
            'reproducibility':'File-level bytes; compressed SHA is specific to this actual build.'}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--official-skill-archive',required=True,type=Path)
    p.add_argument('--output',required=True,type=Path)
    p.add_argument('--target',choices=('chatgpt-plugin','standalone-skill'),required=True)
    a=p.parse_args()
    try:result=build(a.official_skill_archive,a.output,a.target)
    except (ValueError,KeyError,TypeError,OSError,zipfile.BadZipFile) as error:
        raise SystemExit('Packaging validation failed: '+type(error).__name__)
    print(json.dumps(result,ensure_ascii=False,indent=2))
if __name__=='__main__':main()
