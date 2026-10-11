#!/usr/bin/env python3
"""Exercise reversible source packaging, integrity errors and publication gating."""
from pathlib import Path
import gzip
import hashlib
import json
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

from build_cloud_skills import CLOUD_COMMON, PLATFORM_CHECK, acceptance_gate, cloud_skill, encoded_entry
from build_release import write_archive, verify_archive


class CloudReleaseTests(unittest.TestCase):
    def test_gzip_adapter_and_expansion_preserve_exact_original_bytes(self):
        with tempfile.TemporaryDirectory(prefix="cloud-skill 空格 ") as temp:
            root = Path(temp)
            source = root / "source"
            (source / "references").mkdir(parents=True)
            raw = (json.dumps({"original": "全书原文\r\n" * 12000}, ensure_ascii=False) + "\r\n").encode()
            (source / "references/catalog.json").write_bytes(raw)
            entry = encoded_entry(source, "references/catalog.json")
            self.assertEqual(entry["encoding"], "gzip")
            self.assertEqual(gzip.decompress(entry["data"]), raw)
            entries = [entry,
                       {"path": "SKILL.md", "data": b"---\nname: read-fixture\ndescription: Read source.\n---\n"},
                       {"path": "scripts/common.py", "data": CLOUD_COMMON.encode()},
                       {"path": "scripts/platform_package.py", "data": PLATFORM_CHECK.encode()},
                       {"path": "platform-package.json", "data": b'{"unit_id":"fixture"}'}]
            archive = root / "skill.zip"
            write_archive(archive, "read-fixture", entries, {"kind": "cloud-skill", "max_uncompressed_bytes": 29_000_000})
            with zipfile.ZipFile(archive) as z:
                z.extractall(root / "expanded")
            package = root / "expanded/read-fixture"
            check = subprocess.run(["python", str(package / "scripts/platform_package.py"), "--verify"], capture_output=True, text=True)
            self.assertEqual(check.returncode, 0, check.stderr)
            self.assertEqual(json.loads(check.stdout)["reversible_sources_verified"], 1)
            cli = subprocess.run(["python", "-c", "from common import catalog; import json; print(json.dumps(catalog(),ensure_ascii=False))"], cwd=package / "scripts", capture_output=True, text=True)
            self.assertEqual(cli.returncode, 0, cli.stderr)
            self.assertEqual(json.loads(cli.stdout), json.loads(raw))
            expanded = root / "exact-json"
            result = subprocess.run(["python", str(package / "scripts/platform_package.py"), "expand-json", "--output", str(expanded)], capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((expanded / "references/catalog.json").read_bytes(), raw)
            (package / "references/catalog.json.gz").write_bytes(b"corrupted")
            check = subprocess.run(["python", str(package / "scripts/platform_package.py"), "--verify"], capture_output=True, text=True)
            self.assertNotEqual(check.returncode, 0)
            self.assertIn("Package bytes changed", check.stderr)

    def test_wrong_decoded_hash_is_rejected_even_when_zip_bytes_are_valid(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "bad.zip"
            entries = [{"path": "SKILL.md", "data": b"---\nname: read-fixture\ndescription: Read source.\n---\n"},
                       {"path": "references/source.json.gz", "data": gzip.compress(b'{}'), "encoding": "gzip",
                        "decoded_size": 2, "decoded_sha256": "0" * 64}]
            with self.assertRaisesRegex(ValueError, "Decoded original bytes differ"):
                write_archive(p, "read-fixture", entries, {"kind": "cloud-skill"})
            self.assertFalse(p.exists())

    def test_pending_book_cannot_pass_release_gate(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp)
            (p / "references").mkdir()
            (p / "references/study-index.json").write_text(json.dumps({"completed_units": 0,
              "paragraphs_explained": 0, "scan_pages_actually_viewed": 0,
              "original_figures_actually_viewed": 0, "pending_units": ["01"], "units": []}))
            (p / "references/catalog.json").write_text('{"units":[{"id":"01"}]}')
            fixture_check = subprocess.CompletedProcess([], 0, '{"passed":true,"independently_reviewed_paragraphs":1055}', '')
            with patch("build_cloud_skills.subprocess.run", return_value=fixture_check):
                with self.assertRaisesRegex(ValueError, "publication gate is not satisfied"):
                    acceptance_gate(p)

    def test_rejected_real_acceptance_provenance_blocks_publication(self):
        rejected = subprocess.CompletedProcess([], 1, '{"errors":["Held-out answer provenance missing 01"]}', '')
        with patch("build_cloud_skills.subprocess.run", return_value=rejected):
            with self.assertRaisesRegex(ValueError, "saved-answer provenance gate failed"):
                acceptance_gate(Path('/fixture/skills/read-fixture'))

    def test_failed_attempt_is_preserved_and_duplicate_question_is_not_new_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            skill = Path(temp) / "skills/read-fixture"
            (skill / "references/study-evidence").mkdir(parents=True)
            units = ["front", "part-1", "part-2"] + [f"{i:02}" for i in range(1, 35)]
            rows = []
            for uid in units:
                path = f"references/study-evidence/{uid}.json"
                accepted = [{"id": uid + "-q1", "source_question_id": uid + "-q1",
                             "unseen_before_answer": True, "answer_before_feedback": "fixture answer 1",
                             "source_citations": [uid + "-s0001"], "review_result": "supported"},
                            {"id": uid + "-q2", "source_question_id": uid + "-q2",
                             "unseen_before_answer": True, "answer_before_feedback": "fixture answer 2",
                             "source_citations": [uid + "-s0001"], "review_result": "supported"}]
                duplicate = {**accepted[0], "id": uid + "-q1-again"}
                failed = {**accepted[0], "id": uid + "-failed", "review_result": "changes_required"}
                evidence = {"independent_review": {"result": "supported",
                            "reviewer_is_independent": True, "reviewer_identity": "fixture-reviewer",
                            "source_support_findings": ["fixture"], "missing_or_distorted_content": []},
                            "held_out_validation": [failed, *accepted, duplicate],
                            "semantic_truth_certified": False}
                (skill / path).write_text(json.dumps(evidence))
                rows.append({"unit_id": uid, "evidence_path": path})
            index = {"completed_units": 37, "paragraphs_explained": 1055,
                     "scan_pages_actually_viewed": 350, "original_figures_actually_viewed": 83,
                     "pending_units": [], "units": rows}
            (skill / "references/study-index.json").write_text(json.dumps(index))
            (skill / "references/catalog.json").write_text(json.dumps({"units": [{"id": uid} for uid in units]}))
            strict = subprocess.CompletedProcess([], 0, json.dumps({"passed": True,
                "independently_reviewed_paragraphs": 1055, "accepted_unseen_cases": 74}), '')
            with patch("build_cloud_skills.subprocess.run", return_value=strict):
                report = acceptance_gate(skill)
            self.assertEqual(report["held_out_cases"], 74)
            self.assertEqual(report["recorded_case_attempts"], 148)
            self.assertEqual(report["retained_nonaccepted_attempts"], 37)
            # Failed originals remain source records, rather than being pruned.
            for row in rows:
                self.assertEqual(json.loads((skill / row["evidence_path"]).read_bytes())["held_out_validation"][0]["review_result"], "changes_required")
            evidence = json.loads((skill / rows[0]["evidence_path"]).read_bytes())
            evidence["held_out_validation"] = [evidence["held_out_validation"][1], evidence["held_out_validation"][3]]
            (skill / rows[0]["evidence_path"]).write_text(json.dumps(evidence))
            with patch("build_cloud_skills.subprocess.run", return_value=strict):
                with self.assertRaisesRegex(ValueError, "fewer than two distinct"):
                    acceptance_gate(skill)

    def test_cloud_skill_keeps_scope_visible_in_actual_entry(self):
        text = cloud_skill("read-xuexiguan-33", {"id": "33", "title": "33 联结材料", "pdf_start": 317, "pdf_end": 335})
        self.assertIn("name: read-xuexiguan-33", text)
        self.assertIn("原始图像仅含单元 33", text)
        self.assertIn("canonical-skill.md", text)
        self.assertIn("semantic_truth_certified=false", text)


if __name__ == "__main__":
    unittest.main()
