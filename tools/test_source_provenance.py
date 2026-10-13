"""A remote SHA may label release bytes only when the complete Git tree matches."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import build_release

class SourceProvenanceTests(unittest.TestCase):
    def tearDown(self): build_release.configure_remote_checkpoint(None)

    def test_same_tree_remote_records_both_identities_and_rejects_mismatches(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            (root/'package.json').write_text(json.dumps({'repository':{'url':'git+https://github.com/1235357/xuexiguan-agent-skill.git'}}))
            remote={'sha':'b'*40,'tree':{'sha':'c'*40},'url':'https://api.github.com/repos/1235357/xuexiguan-agent-skill/git/commits/'+'b'*40}
            build_release.VERIFIED_REMOTE_COMMIT=remote
            def git(command, **kwargs):
                if command[1]=='status': return b''
                return ('a'*40 if command[1]=='rev-parse' else 'c'*40)+'\n'
            with patch('build_release.subprocess.check_output',side_effect=git):
                r=build_release.source_provenance(root)
                self.assertEqual(r['source_commit'],'b'*40)
                self.assertEqual(r['local_checkout_commit'],'a'*40)
                self.assertTrue(r['local_and_remote_trees_identical'])
                remote['tree']['sha']='d'*40
                with self.assertRaisesRegex(ValueError,'tree differs'): build_release.source_provenance(root)
                remote['tree']['sha']='c'*40;remote['url']='https://example.com'
                with self.assertRaisesRegex(ValueError,'exact repository'): build_release.source_provenance(root)
                remote['sha']='bad'
                with self.assertRaisesRegex(ValueError,'Invalid supplied'): build_release.source_provenance(root)

    def test_dirty_source_is_rejected_even_with_remote_metadata(self):
        build_release.VERIFIED_REMOTE_COMMIT={'sha':'b'*40}
        with patch('build_release.subprocess.check_output',return_value=b' M changed'):
            with self.assertRaisesRegex(ValueError,'clean committed'): build_release.source_provenance(Path('/fixture'))

if __name__=='__main__':unittest.main()
