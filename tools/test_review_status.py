#!/usr/bin/env python3
"""Test current-state derivation against the actual 24-segment chapter 34 review."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path
import unittest

from compile_study import derive_reviewed_segment_status

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / 'docs/acceptance/2026-10-10/shard-17/chapter-34-evidence.json'
REVIEW = ROOT / 'docs/acceptance/2026-10-10/reviews/34.json'


class IndependentReviewStatusTests(unittest.TestCase):
    def setUp(self):
        self.raw_bytes = RAW.read_bytes()
        self.review_bytes = REVIEW.read_bytes()
        self.initial = json.loads(self.raw_bytes)
        self.evidence = deepcopy(self.initial)
        self.evidence['independent_review'] = json.loads(self.review_bytes)
        self.ids = [r['segment_id'] for r in self.initial['segment_checks']]
        self.assertEqual(len(self.ids), 24)
        self.assertEqual({r['status'] for r in self.initial['segment_checks']}, {'needs_review'})

    def derive(self):
        return derive_reviewed_segment_status(
            self.evidence, self.ids, REVIEW.relative_to(ROOT).as_posix(),
            hashlib.sha256(self.review_bytes).hexdigest())

    def test_all_24_actual_supported_findings_promote_with_traceable_initial_state(self):
        self.assertEqual(self.derive(), 24)
        for before, after in zip(self.initial['segment_checks'], self.evidence['segment_checks']):
            self.assertEqual(after['status'], 'supported')
            self.assertEqual(after['initial_reading_status'], before['status'])
            provenance = after['status_derived_from_independent_review']
            self.assertEqual(provenance['review_file'], REVIEW.relative_to(ROOT).as_posix())
            self.assertEqual(provenance['review_file_sha256'], hashlib.sha256(self.review_bytes).hexdigest())
            self.assertEqual(provenance['source_review_path'], self.evidence['independent_review']['source_review_path'])
            restored = deepcopy(after)
            restored['status'] = restored.pop('initial_reading_status')
            del restored['status_derived_from_independent_review']
            self.assertEqual(restored, before)
        # Only the separately loaded compiled object is mutated; the actual audit
        # files, observations and original explanations remain exact.
        self.assertEqual(RAW.read_bytes(), self.raw_bytes)
        self.assertEqual(REVIEW.read_bytes(), self.review_bytes)
        self.assertEqual(self.derive(), 0)

    def test_incomplete_unsupported_or_nonindependent_review_cannot_promote(self):
        mutations = [
            lambda review: review['source_support_findings'].pop(),
            lambda review: review['source_support_findings'][0].update(supported=False),
            lambda review: review['source_support_findings'][0].update(finding=''),
            lambda review: review['source_support_findings'][0].update(source_citations=[]),
            lambda review: review.update(reviewer_is_independent=False),
            lambda review: review.update(reviewer_identity=''),
            lambda review: review.update(reviewer_identity=self.initial['attempt_identity'].split(';', 1)[0]),
            lambda review: review.update(result='changes_required'),
            lambda review: review.update(source_unit_sha256='0' * 64),
            lambda review: review.pop('source_unit_sha256'),
            lambda review: review['source_support_findings'].__setitem__(0, deepcopy(review['source_support_findings'][1])),
            lambda review: review.update(missing_or_distorted_content=['actual unresolved defect']),
        ]
        for mutate in mutations:
            with self.subTest(mutation=mutations.index(mutate)):
                self.evidence = deepcopy(self.initial)
                self.evidence['independent_review'] = json.loads(self.review_bytes)
                mutate(self.evidence['independent_review'])
                before = deepcopy(self.evidence)
                self.assertEqual(self.derive(), 0)
                self.assertEqual(self.evidence, before)
        self.assertEqual(RAW.read_bytes(), self.raw_bytes)
        self.assertEqual(REVIEW.read_bytes(), self.review_bytes)


if __name__ == '__main__':
    unittest.main()
