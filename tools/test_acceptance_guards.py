"""Negative acceptance-gate tests using in-memory copies of preserved evidence.

No originals, historical reviews, source snapshots, or declarations are edited.
These tests establish structural rejection, not actual reading or independence.
"""
import copy
import hashlib
from pathlib import Path
import unittest
from unittest.mock import patch

import verify_acceptance as gate


class AcceptanceGuardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.evidence = gate.SKILL / 'references/study-evidence/01.json'
        cls.paths = sorted((gate.SKILL / 'references/study-evidence').glob('*.json'))
        cls.paths += sorted(gate.AUDIT.glob('shard-*/chapter-*-evidence.json'))
        cls.paths += sorted(gate.AUDIT.glob('shard-*/reviews/*.json'))
        cls.paths += sorted((gate.AUDIT / 'reviews').glob('*.json'))
        cls.before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in cls.paths}

    @classmethod
    def tearDownClass(cls):
        after = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in cls.paths}
        if after != cls.before:
            raise AssertionError('An immutable evidence file changed during read-only tests')

    def mutated(self, mutate, target=None):
        target = target or self.evidence
        original_load = gate.load
        visited = []

        def load(path):
            data = original_load(path)
            if path == target:
                data = copy.deepcopy(data)
                mutate(data)
                visited.append(path)
            return data

        with patch.object(gate, 'load', side_effect=load):
            result = gate.verify(require_complete=True)
        self.assertTrue(visited, 'Mutation target was never read')
        self.assertFalse(result['passed'], result)
        self.assertTrue(result['errors'])
        self.assertFalse(result['semantic_truth_certified'])
        return result

    def test_complete_legacy_corpus_still_passes(self):
        report = gate.verify(require_complete=True)
        self.assertTrue(report['passed'], report['errors'])
        self.assertEqual(report['source_units'], 37)
        self.assertEqual(report['source_paragraphs'], 1055)
        self.assertEqual(report['verified_review_snapshots'], 37)
        self.assertEqual(report['accepted_unseen_cases'], 93)
        self.assertEqual(report['scan_pages_actually_viewed'], 350)
        self.assertEqual(report['original_figures_actually_viewed'], 83)
        self.assertTrue(report['visual_counts_recomputed_from_evidence'])

    def test_reject_wrong_evidence_source_sha(self):
        self.mutated(lambda e: e.update(source_sha256='0' * 64))

    def test_reject_wrong_review_source_sha(self):
        self.mutated(lambda e: e['independent_review'].update(
            source_sha256='0' * 64, source_unit_sha256='0' * 64))

    def test_reject_wrong_reviewed_evidence_sha(self):
        self.mutated(lambda e: e['independent_review'].update(reviewed_evidence_sha256='0' * 64))

    def test_reject_self_reviewer(self):
        self.mutated(lambda e: e['independent_review'].update(reviewer_identity=e['attempt_identity']))

    def test_reject_missing_segment_checks(self):
        self.mutated(lambda e: e.update(segment_checks=[]))

    def test_reject_missing_visual_checks_and_recompute_counts(self):
        report = self.mutated(lambda e: e.update(scan_checks=[], visual_checks=[]))
        self.assertEqual(report['scan_pages_actually_viewed'], 345)
        self.assertEqual(report['original_figures_actually_viewed'], 82)

    def test_reject_nonexistent_review_citations(self):
        self.mutated(lambda e: e['independent_review']['source_support_findings'][0].update(
            source_citations=['nonexistent']))

    def test_reject_nonexistent_primary_citations(self):
        self.mutated(lambda e: e['segment_checks'][0].update(source_citations=['nonexistent']))

    def test_reject_nonexistent_heldout_citations(self):
        self.mutated(lambda e: e['held_out_validation'][0].update(source_citations=['nonexistent']))

    def test_reject_wrong_figure_id_with_same_count(self):
        self.mutated(lambda e: e['visual_checks'][0].update(figure_id='nonexistent'))

    def test_reject_truthy_string_scan_declaration(self):
        self.mutated(lambda e: e['scan_checks'][0].update(actually_viewed='false'))

    def test_reject_truthy_string_figure_declaration(self):
        self.mutated(lambda e: e['visual_checks'][0].update(actually_viewed='false'))

    def test_reject_truthy_string_independence(self):
        self.mutated(lambda e: e['independent_review'].update(reviewer_is_independent='false'))

    def test_reject_wrong_reading_snapshot_hash(self):
        self.mutated(lambda e: e.update(source_reading_evidence_sha256='0' * 64))

    def test_reject_wrong_review_snapshot_hash(self):
        self.mutated(lambda e: e['independent_review'].update(source_review_sha256='0' * 64))

    def test_reject_inflated_summary_counts(self):
        report = self.mutated(lambda index: index.update(scan_pages_actually_viewed=351),
                              gate.SKILL / 'references/study-index.json')
        self.assertEqual(report['scan_pages_actually_viewed'], 350)

    def test_reject_source_path_escape(self):
        with self.assertRaises(ValueError):
            gate.repository_file('../outside-evidence.json')

    def test_legacy_located_citations_and_supplemental_pdf_are_valid(self):
        catalog = gate.load(gate.SKILL / 'references/catalog.json')
        sources = {s['id']: s for s in catalog['segments']}
        source = sources['03-s0001']
        citation = {'segment_id': source['id'],
                    'source_path': 'skills/read-xuexiguan/' + source['unit_text_path'],
                    'pdf_pages': list(range(source['pdf_page'], source['pdf_end'] + 1))}
        self.assertEqual(gate.citations([citation, 'PDF25'], sources, source['id']), {source['id']})
        citation['pdf_pages'] = [350]
        with self.assertRaises(ValueError):
            gate.citations([citation], sources, source['id'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
