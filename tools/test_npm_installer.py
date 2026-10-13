#!/usr/bin/env python3
"""Verify the actual npm tarball boundary, rather than just package.json intent."""
import json
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

from build_npm_installer import build, ROOT


class NpmInstallerTests(unittest.TestCase):
    def test_actual_pack_contains_only_installer_and_metadata(self):
        with tempfile.TemporaryDirectory(prefix='xue-npm-test-') as temp:
            temp = Path(temp)
            package = temp / 'staging'
            build(ROOT, package)
            result = subprocess.run(['npm', '--cache', str(temp / 'cache'), 'pack', str(package),
                                     '--ignore-scripts', '--json', '--pack-destination', str(temp)],
                                    capture_output=True, text=True, check=True)
            info = json.loads(result.stdout)[0]
            expected = {'README.md', 'bin/install.mjs', 'package.json'}
            self.assertEqual({f['path'] for f in info['files']}, expected)
            self.assertLess(info['size'], 100_000)
            with tarfile.open(temp / info['filename']) as archive:
                self.assertEqual(set(archive.getnames()), {'package/' + p for p in expected})
                self.assertEqual(archive.extractfile('package/bin/install.mjs').read(), (ROOT / 'bin/install.mjs').read_bytes())
                manifest = json.load(archive.extractfile('package/package.json'))
                self.assertIs(manifest['private'], False)
                self.assertNotIn('scripts', manifest)
                self.assertNotIn('dependencies', manifest)
            result = subprocess.run(['node', str(package / 'bin/install.mjs'), '--help'], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            result = subprocess.run(['node', str(package / 'bin/install.mjs'), '--target', str(temp / 'installed')], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('--source', result.stderr)
            self.assertFalse((temp / 'installed').exists())

    def test_existing_or_repository_output_is_refused(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                build(ROOT, Path(temp))
        with self.assertRaises(ValueError):
            build(ROOT, ROOT / 'npm-staging')


if __name__ == '__main__':
    unittest.main()
