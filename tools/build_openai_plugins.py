#!/usr/bin/env python3
"""Wrap existing chapter Skills as separate OpenAI plugins without changing their bytes.

Limits are specific to the plugin ZIP entrypoint, not standalone Skill saving.
Sources: https://developers.openai.com/plugins/deploy/submission-errors
         https://developers.openai.com/plugins/build/plugins
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import unicodedata
import zipfile

from build_release import digest, verify_archive, zip_info, committed_checkpoint, atomic_text, configure_remote_checkpoint, source_provenance

ROOT = Path(__file__).resolve().parents[1]
MAX_ZIP = 100_000_000  # conservative interpretation of the documented 100 MB
MAX_TOTAL = 512 * 1024 * 1024
MAX_MEMBER = 100 * 1024 * 1024
MAX_ENTRIES = 5000


def limits(size: int, total: int, count: int, largest: int) -> None:
    if size > MAX_ZIP: raise ValueError('archive_too_large: compressed plugin ZIP exceeds 100 MB')
    if total > MAX_TOTAL: raise ValueError('archive_uncompressed_too_large: exceeds 512 MiB')
    if count > MAX_ENTRIES: raise ValueError('archive_too_many_entries: exceeds 5000')
    if largest > MAX_MEMBER: raise ValueError('archive_member_too_large: exceeds 100 MiB')


def validate_plugin(archive: Path) -> dict:
    import yaml
    with zipfile.ZipFile(archive) as z:
        entries = z.infolist()
        limits(archive.stat().st_size, sum(p.file_size for p in entries), len(entries), max((p.file_size for p in entries), default=0))
        normalized = set()
        for p in entries:
            parts = PurePosixPath(p.filename).parts
            if not parts or p.filename.startswith('/') or '..' in parts or '\\' in p.filename or re.match(r'^[A-Za-z]:', p.filename):
                raise ValueError('Unsafe archive path')
            key = unicodedata.normalize('NFC', p.filename).casefold()
            if key in normalized: raise ValueError('archive_member_path_normalization_collision')
            normalized.add(key)
            if stat.S_ISLNK(p.external_attr >> 16): raise ValueError('Archive symlink refused')
            if p.flag_bits & 1 or p.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError('archive_member_unreadable')
        manifests = [p.filename for p in entries if p.filename == 'plugin.json' or (len(PurePosixPath(p.filename).parts) == 2 and p.filename.endswith('/plugin.json'))]
        if len(manifests) != 1: raise ValueError('archive_plugin_files_missing: one root plugin.json is required')
        manifest_path = manifests[0]
        prefix = manifest_path[:-len('plugin.json')]
        if any(not p.filename.startswith(prefix) for p in entries): raise ValueError('plugin_root_has_siblings')
        plugin = json.loads(z.read(manifest_path))
        name = plugin.get('name', '')
        if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', name): raise ValueError('Invalid plugin name')
        if not isinstance(plugin.get('author'), dict) or not plugin['author'].get('name'):
            raise ValueError('plugin_developer_missing: author.name is required')
        interface = plugin.get('extensions', {}).get('com.openai', {}).get('interface', {})
        if not interface.get('longDescription'):
            raise ValueError('plugin_long_description_missing')
        skills = []
        for p in entries:
            rel = p.filename[len(prefix):]
            if re.fullmatch(r'skills/[^/]+/SKILL.md', rel):
                text = z.read(p).decode('utf-8')
                match = re.match(r'---\r?\n(.*?)\r?\n---(?:\r?\n|$)', text, re.S)
                if not match: raise ValueError('Missing Skill frontmatter')
                front = yaml.safe_load(match[1])
                skill_name = front.get('name', '')
                if skill_name != rel.split('/')[1] or not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', skill_name): raise ValueError('Invalid Skill name')
                if len(name + ':' + skill_name) > 64: raise ValueError('Plugin and Skill namespace exceeds 64 characters')
                if not isinstance(front.get('description'), str) or not 0 < len(front['description']) <= 1024: raise ValueError('Invalid Skill description')
                skills.append(skill_name)
        if not skills: raise ValueError('archive_plugin_files_missing: no skills/<name>/SKILL.md')
        bad = z.testzip()
        if bad: raise ValueError('ZIP CRC mismatch: ' + bad)
    return {'plugin': name, 'skills': skills, 'entries': len(entries), 'compressed_bytes': archive.stat().st_size,
            'uncompressed_bytes': sum(p.file_size for p in entries), 'documented_archive_limits_passed': True,
            'hosted_import_tested': False}


def wrap(source: Path, output: Path) -> dict:
    checked = verify_archive(source)
    if checked['kind'] != 'cloud-skill': raise ValueError('Input must be an existing standalone Cloud Skill')
    if output.exists(): raise ValueError('Refusing to overwrite existing plugin archive')
    with zipfile.ZipFile(source) as original:
        top = checked['root']
        original_manifest = json.loads(original.read(top + '/release-manifest.json'))
        unit = original_manifest['unit_id']
        name = 'xuexiguan-' + unit
        plugin = {'$schema': 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json',
                  'name': name, 'version': original_manifest['version'], 'author': {'name': '1235357'},
                  'description': 'Complete Xuexiguan text with original visuals for unit ' + unit + '.',
                  'extensions': {'com.openai': {'interface': {
                      'displayName': '学习观 · ' + unit, 'shortDescription': '全书文字与本章原图',
                      'longDescription': '完整全书文字、独立校对与历史证据；原始扫描及插图仅覆盖本单元，其他图像见对应章节包。',
                      'developerName': '1235357', 'category': 'Productivity',
                      'capabilities': ['Read'], 'defaultPrompt': ['Use $' + top + ' to read and apply the source.']}}}}
        output.parent.mkdir(parents=True, exist_ok=True)
        temporary = output.with_suffix(output.suffix + '.partial')
        try:
            with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as z:
                z.writestr(zip_info(name + '/plugin.json'), json.dumps(plugin, ensure_ascii=False, indent=2).encode() + b'\n')
                for p in original.infolist():
                    target = name + '/skills/' + p.filename
                    info = zip_info(target, (p.external_attr >> 16) & 0o777, p.compress_type == zipfile.ZIP_STORED)
                    with original.open(p) as src, z.open(info, 'w', force_zip64=True) as dst:
                        shutil.copyfileobj(src, dst, 1024 * 1024)
            report = validate_plugin(temporary)
            with zipfile.ZipFile(temporary) as z:
                expected = {name + '/plugin.json'} | {name + '/skills/' + p.filename for p in original.infolist()}
                if set(z.namelist()) != expected: raise ValueError('Unexpected wrapper payload')
                for p in original.infolist():
                    if hashlib.sha256(original.read(p)).digest() != hashlib.sha256(z.read(name + '/skills/' + p.filename)).digest():
                        raise ValueError('Original Skill bytes changed')
            temporary.rename(output)
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    return {'file': output.name, 'kind': 'openai-cloud-plugin', 'size': output.stat().st_size,
            'sha256': digest(output), 'source_commit': original_manifest['source_commit'], 'unit_id': unit,
            'original_skill_files_byte_identical': True, **report}


def build(root: Path, assets: Path, output: Path) -> dict:
    commit = committed_checkpoint(root)
    collection = json.loads((assets / 'cloud-release-assets.json').read_text())
    if collection['source_commit'] != commit: raise ValueError('Cloud assets do not match the current committed source')
    if root == output or root in output.parents: raise ValueError('Output must be outside source')
    rows = []
    for item in collection['packages']:
        source = assets / item['file']
        if source.parent != assets or digest(source) != item['sha256']: raise ValueError('Cloud source identity differs')
        row = wrap(source, output / ('xuexiguan-' + item['unit_id'] + '-openai-plugin.zip'))
        rows.append(row)
        print(json.dumps({'unit_id': item['unit_id'], 'plugin_zip_validated': True}), flush=True)
    if committed_checkpoint(root) != commit: raise ValueError('Source changed during packaging')
    report = {'schema': 'openai-chapter-plugins/1', 'source_commit': commit, 'version': collection['version'],
              'packages': rows, 'package_count': len(rows), 'source_provenance': source_provenance(root), 'hosted_import_tested': False}
    atomic_text(output / 'openai-plugin-assets.json', json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    atomic_text(output / 'OPENAI-SHA256SUMS.txt', ''.join(r['sha256'] + '  ' + r['file'] + '\n' for r in rows))
    return report


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=ROOT)
    p.add_argument('--verified-remote-commit', type=Path)
    p.add_argument('--assets', type=Path)
    p.add_argument('--output', type=Path)
    p.add_argument('--verify', type=Path)
    a = p.parse_args()
    configure_remote_checkpoint(a.verified_remote_commit)
    if a.verify: print(json.dumps(validate_plugin(a.verify), ensure_ascii=False, indent=2))
    elif a.assets and a.output: build(a.root.resolve(), a.assets.resolve(), a.output.resolve())
    else: p.error('--assets and --output are required to build')
