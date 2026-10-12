"""Forward-use contracts for complete reading, retrieval, and safe restoration.

Run: python scripts/test_contract.py [--report /ABS/PATH/tests.json]
Uses bundled source evidence and temporary outputs, never edits originals.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from common import ROOT, catalog, checked_path, digest, load_json, read_utf8


def cli(script, *arguments, cwd=None, good=True):
    if script in ("book.py","reading_ledger.py","understanding.py"):
        arguments = (*arguments,"--prior-transcription")
    result = subprocess.run([sys.executable,str(ROOT/"scripts"/script),*map(str,arguments)],
                            cwd=cwd,capture_output=True,text=True,encoding="utf-8")
    if good and result.returncode:
        raise AssertionError(result.stderr)
    if not good and result.returncode==0:
        raise AssertionError("Expected a rejected command")
    return result


class Contracts(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=catalog()
        cls.original=load_json(checked_path(cls.data["book_root"]+"/Assets/Audit/page-transcriptions.json"))
        cls.manifest=load_json(ROOT/"assets/preservation-manifest.json")

    def test_page_returns_complete_original_from_unrelated_directory(self):
        with tempfile.TemporaryDirectory() as work:
            for n in [2,9,184,185,337,350]:
                result=json.loads(cli("book.py","page",n,"--json",cwd=work).stdout)
                self.assertEqual(result["text"],self.original[f"page-{n:04d}.md"]["utf8"])
                self.assertTrue(Path(result["scan_absolute_path"]).is_file())
                self.assertEqual(result["pdf_page"],n)

    def test_chapter_keeps_every_page_and_separate_annotation(self):
        result=json.loads(cli("book.py","chapter","02","--include-annotations","--json").stdout)
        self.assertEqual([p["pdf_page"] for p in result["pages"]],list(range(13,25)))
        for p in result["pages"]:
            self.assertEqual(p["text"],self.original[f"page-{p['pdf_page']:04d}.md"]["utf8"])
        self.assertEqual(result["annotation"]["content_layer"],"prior_editor_annotation")
        self.assertEqual(result["annotation"]["text"],read_utf8(result["unit"]["annotation_path"]))
        plain=cli("book.py","chapter","02","--include-annotations").stdout
        self.assertIn("以下是编者批注，独立于作者原文",plain)

    def test_segments_preserve_heading_alias_and_cross_page_context(self):
        result=json.loads(cli("book.py","segment","02-s0019","--json").stdout)
        self.assertEqual(result["segments"][0]["title"],"真正的 X")
        self.assertIn("X",result["text"])
        contextual=json.loads(cli("book.py","segment","01-s0012","--context","2","--json").stdout)
        self.assertEqual(len(contextual["segments"]),5)
        self.assertIn("经验预测",contextual["text"])
        self.assertTrue(contextual["scan_paths"])

    def test_search_discloses_limits_and_source_layers(self):
        first=json.loads(cli("book.py","search","预测","--limit","2","--json").stdout)
        self.assertGreater(first["total_matches"],2)
        self.assertEqual(first["returned_matches"],2)
        self.assertTrue(first["truncated"])
        self.assertTrue(all(x["content_layer"]=="prior_page_transcription" for x in first["matches"]))
        second=json.loads(cli("book.py","search","预测","--limit","2","--offset","2","--json").stdout)
        self.assertNotEqual(first["matches"],second["matches"])
        beyond=json.loads(cli("book.py","search","预测","--offset","100000","--json").stdout)
        self.assertEqual(beyond["returned_matches"],0)
        editor=json.loads(cli("book.py","search","本单元脉络","--scope","editor","--json").stdout)
        self.assertTrue(editor["matches"])
        self.assertTrue(all(x["content_layer"]!="prior_page_transcription" for x in editor["matches"]))

    def test_bracketed_wiki_protocol_and_heading_transclusion(self):
        unit=self.data["units"][2]
        original_path=unit["source_note"].split("Obsidian prepared/",1)[1].removesuffix(".md")
        wiki=json.loads(cli("book.py","resolve","[["+original_path+"|作者原文]]","--json").stdout)
        self.assertTrue(Path(wiki["absolute_path"]).is_file())
        protocol=json.loads(cli("book.py","resolve","obsidian://jiangou-reader?unit=01&segment=01-s0012","--json").stdout)
        self.assertEqual(protocol["segment_id"],"01-s0012")
        self.assertEqual(protocol["pdf_page"],10)
        annotation=json.loads(cli("book.py","note","附录/全书解说与批注#第01章 何以避害","--json").stdout)
        original=next(u for u in self.data["units"] if u["id"]=="01")
        self.assertEqual(annotation["text"],read_utf8(original["annotation_path"]))
        cli("book.py","resolve","../../../../../../../../etc/passwd",good=False)

    def test_figures_and_full_native_scenes_are_reachable(self):
        figure=json.loads(cli("book.py","figure","1-1","--json").stdout)
        self.assertEqual(figure["figures"][0]["pdf_page"],9)
        self.assertTrue(Path(figure["figures"][0]["absolute_path"]).is_file())
        count=0
        for drawing in self.data["drawings"]:
            result=json.loads(cli("book.py","drawing",drawing["id"],"--json").stdout)
            self.assertEqual(result["scene"],load_json(checked_path(drawing["scene_path"])))
            count+=len(result["scene"]["elements"])
        self.assertEqual(count,237)

    def test_original_zip_and_pdf_restore_byte_for_byte(self):
        with tempfile.TemporaryDirectory() as work:
            pdf=Path(work)/"source.pdf"
            archive=Path(work)/"source.zip"
            cli("restore.py","pdf","--output",pdf)
            pdf_record=next(x for x in self.manifest["entries"] if x.get("archive_path","").endswith(".pdf"))
            self.assertEqual(digest(pdf),pdf_record["sha256"])
            self.assertEqual(pdf.stat().st_size,224858829)
            cli("restore.py","archive","--output",archive)
            self.assertEqual(digest(archive),self.manifest["archive"]["sha256"])
            with zipfile.ZipFile(archive) as z:
                self.assertEqual(z.namelist(),[x["archive_path"] for x in self.manifest["entries"]])
                self.assertIsNone(z.testzip())
            self.assertEqual(json.loads(cli("restore.py","pdf","--output",pdf).stdout)["status"],"existing-identical")

    def test_restoration_does_not_overwrite_existing_different_bytes(self):
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"keep.pdf";path.write_bytes(b"Keep this existing file")
            cli("restore.py","pdf","--output",path,good=False)
            self.assertEqual(path.read_bytes(),b"Keep this existing file")

    def test_ledger_keeps_text_and_visual_activity_separate(self):
        with tempfile.TemporaryDirectory() as work:
            ledger=Path(work)/"synthetic-test-ledger.json"
            initial=json.loads(cli("reading_ledger.py","init","--file",ledger).stdout)
            self.assertEqual(initial["text_pages_read"],0)
            marked=json.loads(cli("reading_ledger.py","mark","--file",ledger,"--pages","8-9","--text-read",
                                  "--note","synthetic contract test; not a reading claim").stdout)
            self.assertEqual(marked["text_pages_read"],2)
            self.assertEqual(marked["scan_pages_viewed"],0)
            self.assertFalse(marked["full_text_read"])
            self.assertFalse(marked["full_visual_review"])
            cli("reading_ledger.py","mark","--file",ledger,"--pages","351","--text-read",good=False)

    def test_invalid_requests_fail_explicitly(self):
        for args in [("page","0"),("page","351"),("chapter","35"),("segment","missing"),("figure","99-99"),
                     ("search","x","--limit","0"),("search","[","--regex")]:
            result=cli("book.py",*args,good=False)
            self.assertTrue(result.stderr)

    def test_author_site_keeps_full_versions_and_connected_originals(self):
        verification=json.loads(cli("author_site.py","verify").stdout)
        self.assertEqual(verification["snapshot_bytes_verified"],4)
        self.assertEqual(verification["atlas_concepts"],296)
        self.assertEqual(verification["atlas_chapters"],34)
        for version in ("current","user-uploaded"):
            result=json.loads(cli("author_site.py","guide","g1","--version",version,"--include-original","--json").stdout)
            data=load_json(ROOT/f"references/author-site/c1e-{version}.json")
            self.assertEqual(result["blocks"],[data["guides"][0]])
            self.assertEqual({p["id"] for p in result["original_passages"]},{"p1","p2"})
            self.assertEqual(len(data["guides"]),12)
            self.assertEqual(len(data["passages"]),21)
            self.assertEqual(len(data["preread"]),3)
        atlas=json.loads(cli("author_site.py","atlas").stdout)
        self.assertEqual(atlas,load_json(ROOT/"references/author-site/atlas.json"))
        cli("author_site.py","guide","g99",good=False)

    def test_understanding_packets_cover_every_original_page_and_segment(self):
        covered=[]
        for unit in self.data["units"]:
            result=json.loads(cli("understanding.py","packet",unit["id"],"--json").stdout)
            expected="\n\n".join(self.original[f"page-{p:04d}.md"]["utf8"] for p in range(unit["pdf_start"],unit["pdf_end"]+1))
            self.assertEqual("".join(b["complete_original_text"] for b in result["source_blocks"]),expected)
            covered.extend(b["source"]["id"] for b in result["source_blocks"])
            self.assertNotIn("complete_original_text",result)
        self.assertEqual(covered,[s["id"] for s in self.data["segments"]])

    def test_understanding_template_stays_pending_and_rejects_omissions(self):
        with tempfile.TemporaryDirectory() as work:
            path=Path(work)/"evidence.json"
            cli("understanding.py","template","19","--output",path)
            checked=json.loads(cli("understanding.py","check-evidence",path).stdout)
            self.assertFalse(checked["structured_evidence_complete"])
            self.assertFalse(checked["semantic_truth_certified"])
            self.assertFalse(checked["independent_review_declared"])
            content=load_json(path)
            content["segment_checks"].pop()
            path.write_text(json.dumps(content),encoding="utf-8")
            cli("understanding.py","check-evidence",path,good=False)
            cli("understanding.py","template","19","--output",path,good=False)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--report",type=Path);args=parser.parse_args()
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Contracts)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    report={"status":"PASS" if result.wasSuccessful() else "FAIL","tests_run":result.testsRun,
            "failures":[{"test":str(t),"trace":trace} for t,trace in result.failures],
            "errors":[{"test":str(t),"trace":trace} for t,trace in result.errors],
            "boundary":"Actual CLI and restore tests using source evidence and temporary outputs; synthetic ledger updates are not real reading claims."}
    if args.report:
        args.report.parent.mkdir(parents=True,exist_ok=True);args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
    sys.exit(0 if result.wasSuccessful() else 1)
