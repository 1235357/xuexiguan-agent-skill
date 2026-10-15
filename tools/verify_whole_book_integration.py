#!/usr/bin/env python3
"""Explicit real-corpus acceptance. Missing archive is an error, never a skip.

Hermetic unit tests do not establish full-book preservation. This command requires
the owner's separately provisioned exact private hosted archive; it never fetches
credentials, downloads data, installs, or publishes anything.
"""
import argparse
import json
from pathlib import Path
import tempfile
import unittest
import test_whole_book_distribution as structural
import build_whole_book_distribution as d

PINNED_SHA='6a10ad0979d04127f899c51d11c15ef1dc3d1ca0d7dab73b7c0652335f69f2c3'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--real-source',required=True,type=Path)
    args=parser.parse_args()
    # Validate before loading tests: absent or wrong bytes terminate nonzero.
    files,modes=d.read_source(args.real_source,PINNED_SHA)
    class RealCorpus(structural.WholeBookDistribution):
        @classmethod
        def setUpClass(cls):
            cls.temp=tempfile.TemporaryDirectory();cls.root=Path(cls.temp.name)
            cls.source=args.real_source;cls.sha=PINNED_SHA
            cls.files,cls.modes=files,modes;cls.reports={}
            for target in ('chatgpt-plugin','standalone-skill'):
                cls.reports[target]=d.build(cls.source,cls.sha,cls.root,target)
        def test_complete_source_file_set(self):
            self.assertEqual(len(self.files),2154)
            self.assertEqual(len([p for p in self.files if p.startswith(d.PREFIX)]),2152)
        def test_no_synthetic_fixture_in_real_source(self):
            manifest=json.loads(self.files[d.PREFIX+'release-manifest.json'])
            self.assertFalse(manifest.get('fixture_only',False))
            self.assertEqual(len(manifest['files']),2150)
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RealCorpus))
    if not result.wasSuccessful():raise SystemExit(1)
    print('REAL-SOURCE INTEGRATION PASSED: exact pinned archive; 2152 skill files preserved in both targets. Web import remains unverified.')

if __name__=='__main__':main()
