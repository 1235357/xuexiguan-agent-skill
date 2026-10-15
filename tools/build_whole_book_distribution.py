#!/usr/bin/env python3
"""Repackage a hash-pinned existing whole-book plugin without changing skill bytes.

This standalone adapter does not import or execute corpus scripts. Input is the
owner's existing hosted plugin archive, not a substitute for the private original
book release. Publishing or installation is deliberately outside this command.
"""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import stat
import tarfile
import unicodedata
import zipfile

SCHEMA = 'https://agent-plugins.org/schemas/1.0.0/plugin.schema.json'
SOURCE_COMMIT = 'ca289e1389f6b5e70e8e43bb0d29e91e78887730'
PLUGIN_NAME = 'xuexiguan-learning-github-bridge'
SKILL = 'read-xuexiguan'
PREFIX = 'skills/' + SKILL + '/'
MAX_ZIP, MAX_TOTAL, MAX_MEMBER, MAX_ENTRIES = 100_000_000, 512*1024**2, 100*1024**2, 5000
# Official plugin archive limits, not a claim that every valid package imports.
LIMITS_URL = 'https://developers.openai.com/plugins/deploy/submission-errors'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_path(name):
    parts = name.split('/')
    if not name or name.startswith('/') or any(p in ('', '.', '..') for p in parts) or '\\' in name or re.match(r'^[A-Za-z]:', name) or '\0' in name:
        raise ValueError('Unsafe archive path: ' + repr(name))
    if 'marketplace.json' in parts or '.git' in parts:
        raise ValueError('Source must not contain marketplaces or Git metadata')
    return unicodedata.normalize('NFC', name).casefold()


def limits(size, total, count, largest):
    if size > MAX_ZIP or total > MAX_TOTAL or count > MAX_ENTRIES or largest > MAX_MEMBER:
        raise ValueError('Documented plugin archive bound exceeded')


def read_source(path, expected_sha256):
    if not re.fullmatch(r'[0-9a-f]{64}', expected_sha256):
        raise ValueError('Exact source SHA256 is required')
    if path.is_symlink() or not path.is_file() or path.stat().st_size > MAX_ZIP:
        raise ValueError('Source must be a bounded regular archive')
    if digest(path.read_bytes()) != expected_sha256:
        raise ValueError('Source archive SHA256 differs')
    files, modes, seen = {}, {}, set()
    total = count = 0
    with tarfile.open(path, 'r:gz') as tar:
        for member in tar:
            count += 1
            key = safe_path(member.name)
            if key in seen:
                raise ValueError('Normalized archive path collision')
            seen.add(key)
            if not member.isdir() and not member.isfile():
                raise ValueError('Links or special archive entries refused')
            total += member.size
            limits(path.stat().st_size, total, count, member.size)
            if member.isdir():
                continue
            raw = tar.extractfile(member).read(member.size + 1)
            if len(raw) != member.size:
                raise ValueError('Archive member length differs')
            files[member.name], modes[member.name] = raw, member.mode & 0o777
    if set(files) - {'plugin.json', '.codex-plugin/plugin.json'} - {p for p in files if p.startswith(PREFIX)}:
        raise ValueError('Unexpected source plugin payload')
    plugin = json.loads(files['plugin.json'])
    if plugin.get('$schema') != SCHEMA or plugin.get('name') != PLUGIN_NAME or plugin.get('version') != '2.0.4':
        raise ValueError('Canonical plugin identity or corpus version differs')
    manifest = json.loads(files[PREFIX + 'release-manifest.json'])
    if manifest.get('source_commit') != SOURCE_COMMIT or manifest.get('version') != '2.0.4':
        raise ValueError('Corpus source identity differs')
    listed = set()
    for row in manifest['files']:
        safe_path(row['path'])
        if row['path'] in listed:
            raise ValueError('Duplicate source manifest entry')
        listed.add(row['path'])
        raw = files[PREFIX + row['path']]
        if len(raw) != row['size'] or digest(raw) != row['sha256']:
            raise ValueError('Corpus source manifest mismatch')
    if not files.get(PREFIX + 'SKILL.md') or len(files[PREFIX + 'SKILL.md']) > 1024**2:
        raise ValueError('Missing or oversized Skill entry')
    catalog = json.loads(files[PREFIX + 'references/proofread/catalog.json'])
    if len(catalog['units']) != 37 or len(catalog['pages']) != 350:
        raise ValueError('Whole-book corpus coverage differs')
    return files, modes


def validate_zip(path, target):
    with zipfile.ZipFile(path) as z:
        entries = z.infolist()
        limits(path.stat().st_size, sum(e.file_size for e in entries), len(entries), max((e.file_size for e in entries), default=0))
        seen = set()
        for e in entries:
            key = safe_path(e.filename)
            if key in seen:
                raise ValueError('Normalized ZIP path collision')
            seen.add(key)
            mode = stat.S_IFMT(e.external_attr >> 16)
            if e.is_dir() or mode not in (0, stat.S_IFREG) or e.flag_bits & 1 or e.compress_type not in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED):
                raise ValueError('Unsupported ZIP member')
        if target == 'chatgpt-plugin':
            if 'plugin.json' not in z.namelist():
                raise ValueError('plugin_manifest_missing')
            plugin = json.loads(z.read('plugin.json'))
            if plugin.get('$schema') != SCHEMA or plugin.get('name') != PLUGIN_NAME:
                raise ValueError('Plugin identity differs')
            if PREFIX + 'SKILL.md' not in z.namelist():
                raise ValueError('Plugin Skill entry missing')
        elif target == 'standalone-skill':
            if SKILL + '/SKILL.md' not in z.namelist() or any(not p.startswith(SKILL + '/') for p in z.namelist()):
                raise ValueError('Standalone Skill layout differs')
        else:
            raise ValueError('Unknown distribution target')
        if z.testzip():
            raise ValueError('ZIP CRC mismatch')
    return {'file_count': len(entries), 'uncompressed_bytes': sum(e.file_size for e in entries)}


def build(source, expected_sha256, output, target, distribution_version='2.0.5'):
    if target not in ('chatgpt-plugin', 'standalone-skill'):
        raise ValueError('Unknown distribution target')
    if distribution_version != '2.0.5':
        raise ValueError('This reviewed distribution adapter is scoped to 2.0.5')
    files, modes = read_source(source, expected_sha256)
    payload = {p: raw for p, raw in files.items() if p.startswith(PREFIX)}
    if target == 'chatgpt-plugin':
        for path in ('plugin.json', '.codex-plugin/plugin.json'):
            manifest = json.loads(files[path])
            if manifest.get('name') != PLUGIN_NAME or manifest.get('version') != '2.0.4':
                raise ValueError('Plugin overlay identity differs')
            manifest['version'] = distribution_version
            payload[path] = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
        filename = 'xuexiguan-learning-v' + distribution_version + '-chatgpt-plugin.zip'
    else:
        payload = {SKILL + '/' + p[len(PREFIX):]: raw for p, raw in payload.items()}
        filename = 'read-xuexiguan-v' + distribution_version + '-standalone-skill.zip'
    output.mkdir(parents=True, exist_ok=True)
    archive = output / filename
    if archive.exists():
        raise ValueError('Existing output preserved')
    # The .partial file is exclusively created; no source or older release is overwritten.
    partial = output / (filename + '.partial')
    with partial.open('xb') as stream:
        with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for p, raw in sorted(payload.items()):
                safe_path(p)
                info = zipfile.ZipInfo(p, (2026, 10, 15, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.create_system = 3
                source_path = PREFIX + p[len(SKILL)+1:] if target == 'standalone-skill' else p
                info.external_attr = (stat.S_IFREG | modes[source_path]) << 16
                z.writestr(info, raw)
    checked = validate_zip(partial, target)
    with zipfile.ZipFile(partial) as z:
        if set(z.namelist()) != set(payload):
            raise ValueError('Output file set differs')
        for p, raw in payload.items():
            if z.read(p) != raw:
                raise ValueError('Output bytes differ')
        for p, raw in files.items():
            if p.startswith(PREFIX):
                dest = p if target == 'chatgpt-plugin' else SKILL + '/' + p[len(PREFIX):]
                if z.read(dest) != raw:
                    raise ValueError('Corpus byte preservation failed')
    partial.rename(archive)
    return {'file': filename, 'sha256': digest(archive.read_bytes()), 'compressed_bytes': archive.stat().st_size, **checked,
            'source_archive_sha256': expected_sha256, 'corpus_source_commit': SOURCE_COMMIT, 'corpus_version': '2.0.4',
            'distribution_version': distribution_version, 'target': target, 'all_skill_bytes_preserved': True,
            'canonical_plugin_name': PLUGIN_NAME, 'new_plugin_created': False, 'hosted_import_tested': False,
            'known_limitation': 'The 2.0.4 valid-layout candidate also failed web import; packaging does not establish an importer fix.'}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source-hosted-archive', required=True, type=Path)
    p.add_argument('--source-sha256', required=True)
    p.add_argument('--output', required=True, type=Path)
    p.add_argument('--target', choices=('chatgpt-plugin', 'standalone-skill'), required=True)
    a = p.parse_args()
    print(json.dumps(build(a.source_hosted_archive, a.source_sha256, a.output, a.target), ensure_ascii=False, indent=2))

if __name__ == '__main__':
    main()
