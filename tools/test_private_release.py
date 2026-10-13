"""No-network tests for the complete-book publication privacy gate."""
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from publish_release import require_private_repository, publish

REPO = '1235357/xuexiguan-agent-skill'

class PrivateReleaseTests(unittest.TestCase):
    def test_requires_exact_repo_and_explicit_private_true(self):
        for state in ({}, {'full_name': REPO, 'private': False},
                      {'full_name': REPO, 'private': 'true'},
                      {'full_name': '1235357/other', 'private': True}):
            with self.subTest(state=state), patch('publish_release.api', return_value=state) as api:
                with self.assertRaisesRegex(ValueError, 'verified private'):
                    require_private_repository(REPO, 'fixture-not-a-credential')
                api.assert_called_once_with('/repos/' + REPO, 'fixture-not-a-credential')
        with patch('publish_release.api', return_value={'full_name': REPO, 'private': True}):
            self.assertIs(require_private_repository(REPO, 'fixture')['private'], True)

    def test_public_preflight_stops_before_asset_io_or_remote_mutations(self):
        args = SimpleNamespace(repository=REPO, tag='v2.0.2', commit='a'*40,
                               credential_file=Path('/nonexistent-fixture'))
        with patch('publish_release.credential', return_value='fixture'), \
             patch('publish_release.api', return_value={'full_name': REPO, 'private': False}) as api, \
             patch('publish_release.upload') as upload:
            with self.assertRaisesRegex(ValueError, 'verified private'):
                publish(args)
            api.assert_called_once_with('/repos/' + REPO, 'fixture')
            upload.assert_not_called()

if __name__ == '__main__':
    unittest.main()
