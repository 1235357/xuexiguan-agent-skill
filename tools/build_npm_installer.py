#!/usr/bin/env python3
"""Build an installer-only npm package; book bytes never enter this package."""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]


def build(root: Path, output: Path) -> dict:
    root, output = root.resolve(), output.resolve()
    if output == root or root in output.parents or output in root.parents:
        raise ValueError('npm staging must be outside the source repository')
    if output.exists():
        raise ValueError('Refusing to overwrite an existing npm staging directory')
    source = json.loads((root / 'package.json').read_text())
    manifest = {key: source[key] for key in ('name', 'version', 'type', 'bin', 'engines', 'repository', 'homepage')}
    manifest.update(description='Offline installer for an authorized local copy of the complete Xuexiguan skill. No book content is bundled.',
                    license='UNLICENSED', files=['bin/install.mjs', 'README.md'], private=False)
    output.mkdir(parents=True)
    (output / 'bin').mkdir()
    shutil.copy2(root / 'bin/install.mjs', output / 'bin/install.mjs')
    (output / 'package.json').write_text(json.dumps(manifest, indent=2) + '\n')
    (output / 'README.md').write_text(f'''# Xuexiguan complete-skill installer

Version {source['version']}. This npm package contains only the dependency-free
installer, no book text, scans, annotations, histories, or credentials.
Obtain a complete source clone you are authorized to use first:

    git clone https://github.com/1235357/xuexiguan-agent-skill.git
    git -C xuexiguan-agent-skill checkout v{source['version']}
    npx --yes --package=xuexiguan-agent-skill@{source['version']} xuexiguan-skill-install --source /absolute/path/to/xuexiguan-agent-skill --agent codex --project /absolute/path/to/project

The installer does not download sources, acquire credentials, run bundled
Obsidian plugins, or register a cloud Skill. --source must identify the complete
repository root, including package.json and skills/. --help lists target agents.
--verify compares all source and installed bytes. --upgrade preserves complete
managed backups and refuses modified or unmanaged installations.
''')
    expected = {'package.json', 'README.md', 'bin/install.mjs'}
    actual = {p.relative_to(output).as_posix() for p in output.rglob('*') if p.is_file()}
    if actual != expected:
        raise ValueError('Unexpected npm package payload')
    return {'name': manifest['name'], 'version': manifest['version'], 'files': sorted(actual),
            'book_content_bundled': False, 'staging': str(output)}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(build(args.root, args.output), indent=2))
