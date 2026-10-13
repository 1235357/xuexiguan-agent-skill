#!/usr/bin/env python3
"""Build 37 capacity-bounded Skills with full text and collectively complete visuals.

The canonical complete Skill remains the original-byte authority. Every cloud Skill
contains the complete textual book corpus; only original scan/figure binaries are
partitioned by unit. Full PDF/archive/font/plugin binaries stay in the full release.
"""
from __future__ import annotations
from skill_frontmatter import quoted_scalar

import argparse
import gzip
import hashlib
import json
from pathlib import Path
import subprocess
import sys

from build_release import atomic_text, committed_checkpoint, tracked, write_archive, configure_remote_checkpoint, source_provenance

ROOT = Path(__file__).resolve().parents[1]
SKILL_REL = "skills/read-xuexiguan"
BUDGET = 29_000_000
# Keep room for the final raw acceptance/review trail without removing any source.
JSON_THRESHOLD = 1_024


def load(path: Path):
    return json.loads(path.read_bytes().decode("utf-8"))


def acceptance_gate(skill: Path) -> dict:
    """Require actual complete compiled activity plus recorded peer/application checks."""
    source_repository = skill.parents[1]
    comprehensive = subprocess.run([sys.executable, str(source_repository / "tools/verify_acceptance.py"), "--require-complete"],
        capture_output=True, text=True, check=False)
    if comprehensive.returncode:
        raise ValueError("Full original-byte, per-segment peer review and saved-answer provenance gate failed:\n" + comprehensive.stdout + comprehensive.stderr)
    complete_report = json.loads(comprehensive.stdout)
    if not complete_report.get("passed") or complete_report.get("independently_reviewed_paragraphs") != 1055:
        raise ValueError("The comprehensive acceptance checker did not verify every source segment")
    index = load(skill / "references/study-index.json")
    expected = {"completed_units": 37, "paragraphs_explained": 1055,
                "scan_pages_actually_viewed": 350, "original_figures_actually_viewed": 83}
    errors = [f"{key}: {index.get(key)} != {value}" for key, value in expected.items()
              if index.get(key) != value]
    if index.get("pending_units"):
        errors.append("Pending units: " + ", ".join(index["pending_units"]))
    catalog = load(skill / "references/catalog.json")
    rows = {row["unit_id"]: row for row in index["units"]}
    if set(rows) != {unit["id"] for unit in catalog["units"]}:
        errors.append("Study units do not match the complete original catalogue")
    recorded_attempts = nonaccepted_attempts = 0
    for unit in catalog["units"]:
        uid = unit["id"]
        row = rows.get(uid)
        if row is None:
            continue
        evidence = load(skill / row["evidence_path"])
        review = evidence.get("independent_review", {})
        if (review.get("result") != "supported" or
                review.get("reviewer_is_independent") is not True or
                not review.get("reviewer_identity") or
                not review.get("source_support_findings") or
                review.get("missing_or_distorted_content")):
            errors.append(uid + ": actual independent source review is incomplete")
        validations = evidence.get("held_out_validation", [])
        # The comprehensive checker verifies and deduplicates exact frozen answer
        # provenance. A failed first attempt remains in the audit trail; it must
        # not block later, genuinely fresh accepted applications or be deleted.
        accepted_identities = set()
        for case in validations:
            recorded_attempts += 1
            if (case.get("unseen_before_answer") is not True or
                    not case.get("answer_before_feedback") or
                    not case.get("source_citations") or
                    case.get("review_result") != "supported"):
                nonaccepted_attempts += 1
                continue
            response = case.get("answer_response", {})
            identity = (response.get("source_question_id") or
                        case.get("source_question_id") or response.get("id") or
                        case.get("id"))
            if identity:
                accepted_identities.add(identity)
        if len(accepted_identities) < 2:
            errors.append(uid + ": fewer than two distinct accepted held-out applications")
        if evidence.get("semantic_truth_certified") is not False:
            errors.append(uid + ": finite review must not claim universal semantic certification")
    if errors:
        raise ValueError("Cloud publication gate is not satisfied:\n" + "\n".join(errors))
    return {**expected, "independently_reviewed_units": 37,
            "held_out_cases": complete_report["accepted_unseen_cases"],
            "recorded_case_attempts": recorded_attempts,
            "retained_nonaccepted_attempts": nonaccepted_attempts,
            "semantic_truth_certified": False,
            "full_source_and_saved_answer_acceptance": complete_report,
            "boundary": "Recorded actual reading, independent review and finite applications; no guarantee of every possible interpretation of author intent."}


def encoded_entry(skill: Path, relative: str, *, archive_path: str | None = None, source_relative: str | None = None) -> dict:
    source = skill / relative
    path = archive_path or relative
    provenance = source_relative or SKILL_REL + "/" + relative
    long_reading_text = relative.startswith(("references/units/", "references/study/",
        "references/proofread/units/", "references/proofread/study/")) and relative.endswith(".md") and source.stat().st_size >= 8_192
    if (relative.endswith(".json") and source.stat().st_size >= JSON_THRESHOLD) or long_reading_text:
        original = source.read_bytes()
        return {"path": path + ".gz", "data": gzip.compress(original, compresslevel=9, mtime=0),
                "source_relative": provenance,
                "encoding": "gzip", "decoded_size": len(original),
                "decoded_sha256": hashlib.sha256(original).hexdigest()}
    return {"path": path, "source": source,
            "source_relative": provenance}


def bytes_entry(relative: str, value: str | bytes) -> dict:
    return {"path": relative, "data": value.encode("utf-8") if isinstance(value, str) else value}


CLOUD_COMMON = '''"""Cloud read-only adapter; canonical common.py is preserved beside this file."""
from pathlib import Path
import gzip
import hashlib
import json

ROOT = Path(__file__).resolve().parents[1]

def load_json(path):
    path = Path(path)
    if path.is_file():
        data = path.read_bytes()
    else:
        packed = Path(str(path) + ".gz")
        data = gzip.decompress(packed.read_bytes())
    return json.loads(data.decode("utf-8"))

def digest(path):
    sha = hashlib.sha256()
    path = Path(path)
    stream = path.open("rb") if path.is_file() else gzip.open(str(path) + ".gz", "rb")
    with stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            sha.update(block)
    return sha.hexdigest()

def checked_path(relative):
    path = (ROOT / relative).resolve()
    if path != ROOT and ROOT not in path.parents:
        raise ValueError("Path escapes skill directory")
    return path

def catalog():
    return load_json(ROOT / "references/catalog.json")

def reading_catalog():
    active = ROOT / "references/proofread/active.json"
    if not active.is_file():
        return catalog()
    state = load_json(active)
    report = load_json(checked_path(state["report"]))
    if state.get("complete") is not True or report.get("passed") is not True:
        raise ValueError("Active proofreading layer is incomplete; inspect its report")
    return load_json(checked_path(state["catalog"]))

def read_utf8(relative):
    path = checked_path(relative)
    return (path.read_bytes() if path.is_file() else gzip.decompress(Path(str(path) + ".gz").read_bytes())).decode("utf-8")

def absolute(relative):
    return str(checked_path(relative))
'''


PLATFORM_CHECK = '''#!/usr/bin/env python3
"""Verify all packaged bytes and all reversible gzip source representations offline."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def sha(data):
    return hashlib.sha256(data).hexdigest()

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="?", choices=["status", "expand-json", "expand-sources"], default="status")
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    scope = json.loads((ROOT / "platform-package.json").read_bytes())
    if not args.verify and args.command not in ("expand-json", "expand-sources"):
        print(json.dumps(scope, ensure_ascii=False, indent=2))
        return
    manifest = json.loads((ROOT / "release-manifest.json").read_bytes())
    count = decoded = total = 0
    for row in manifest["files"]:
        p = (ROOT / row["path"]).resolve()
        if ROOT not in p.parents or p.is_symlink():
            raise ValueError("Unsafe manifest path")
        data = p.read_bytes()
        if len(data) != row["size"] or sha(data) != row["sha256"]:
            raise ValueError("Package bytes changed: " + row["path"])
        if row.get("encoding") == "gzip":
            raw = gzip.decompress(data)
            if len(raw) != row["decoded_size"] or sha(raw) != row["decoded_sha256"]:
                raise ValueError("Decoded canonical bytes differ: " + row["path"])
            decoded += 1
        count += 1
        total += len(data)
    total += (ROOT / "release-manifest.json").stat().st_size
    if total >= 29_000_000:
        raise ValueError("Cloud upload exceeds conservative uncompressed byte budget")
    expanded = None
    if args.command in ("expand-json", "expand-sources"):
        if not args.output:
            parser.error("Source expansion requires --output outside the uploaded Skill")
        target = args.output.resolve()
        if target == ROOT or ROOT in target.parents or target in ROOT.parents:
            raise ValueError("Expansion output must not contain or be inside the uploaded Skill")
        current = target
        while True:
            if current.is_symlink():
                raise ValueError("Symlink expansion output refused")
            if current == current.parent:
                break
            current = current.parent
        for row in manifest["files"]:
            if row.get("encoding") != "gzip":
                continue
            destination = target / row["path"][:-3]
            raw = gzip.decompress((ROOT / row["path"]).read_bytes())
            destination.parent.mkdir(parents=True, exist_ok=True)
            if destination.is_symlink() or (destination.exists() and destination.read_bytes() != raw):
                raise ValueError("Existing different expansion output is preserved")
            if not destination.exists():
                with destination.open("xb") as stream:
                    stream.write(raw)
        expanded = str(target)
    print(json.dumps({"passed": True, "files_verified": count,
          "reversible_sources_verified": decoded, "uncompressed_bytes": total,
          "unit_id": scope["unit_id"], "full_original_canonical_release": False,
          "expanded_json_output": expanded,
          "semantic_truth_certified": False}, ensure_ascii=False, indent=2))

if __name__ == "__main__":
    main()
'''


def cloud_skill(name: str, unit: dict) -> str:
    uid = unit["id"]
    title = unit["title"]
    description = f"Read and apply the complete original Chinese book 学习观 by 于建国 with exact full text, separately labelled old and new annotations, and source-based chapter reconstruction. Use for full-book learning diagnosis and {title}; this capacity-bounded package includes all book text and the original scans/figures of unit {uid}."
    return f'''---
name: {name}
description: {quoted_scalar(description)}
---

# 《学习观》：{title}的云端 Skill

从书籍原文、原始扫描和作者章节脉络建立论证，再读有明确标识的新增带读。原作者、作者网站版本、前阶段编者和本轮解释始终分开。本包含全书350页文字、37单元完整正文与全部旧批注、37单元逐段带读及来源复核；原始图像仅含单元 {uid}（PDF {unit['pdf_start']}–{unit['pdf_end']}）。需要其他章节的视觉校对时，导入对应单元包，不能把未装入的图片说成已看过。

先执行 `python scripts/platform_package.py --verify` 核对全部包内源字节及可逆gzip内容，再读 [包范围](platform-package.json) 与 [全书理解协议](references/understanding-protocol.md)。网络和运行时安装依赖均非必要条件，脚本只用Python标准库。

默认入口使用完整的最终逐字校对层，页、章、原段带读与前章定义保持同一版本。当前修正和原印疑点见 `references/proofread/report.json`；旧理解证据使用 `--prior-transcription` 核验，不能混入当前正文。

1. 执行 `python scripts/book.py index` 和 `python scripts/understanding.py path`，识别本章的前后依赖。
2. 执行 `python scripts/book.py chapter {uid} --include-annotations` 读取完整原文与明确标识的前阶段编者批注。
3. 执行 `python scripts/study.py chapter {uid}`，逐段按“完整原段 → 本轮带读”阅读。参照 [本轮带读协议](references/study-protocol.md)，保留定义、条件、反例、限定以及推理顺序。
4. 从 `python scripts/book.py page PAGE` 或 `figure ID` 返回的路径打开本包当前单元的PNG，核对原页和图示；先执行 `python scripts/platform_package.py` 判断视觉范围。
5. 执行 `python scripts/understanding.py packet {uid} --json --with-prior-definitions --include-annotations`，读取全部相关先前定义。对于全书问题，仍须按依赖顺序逐章读取全书完整文字，不能用单一摘要替代正文。
6. 作者网站包含两份原HTML及SVG属性完整版本；用 `python scripts/author_site.py preread`、`guide g1 --include-original` 和 `atlas` 读取作者带读以及34章296概念的配套网站导航，按 [网站来源边界](references/author-site.md) 区分它与书籍原文。
7. 实际回答新情境时，先写答案和原段定位，再给反馈。依据 [学习诊断](references/apply-learning-diagnosis.md) 分辨模型与代理、材料与测试，保持 `semantic_truth_certified=false`；37单元（34章及前置／分部文字）的有限源复核和未见应用不能承诺吸收所有可能作者意图。

书内56份原Markdown（包括4份Excalidraw文件）、四个完整场景、原SVG/HTML、审校数据与所有新阅读证据均可读取。JSON及较长的完整单元／带读Markdown使用标准gzip可逆存储；`common.py`自动读取同名`.gz`，解码后字节与完整源相同。直接读取被压缩的文档时使用阅读CLI，或执行 `platform_package.py expand-sources --output /ABS/PATH` 到包外还原。完整原`common.py`另存 `scripts/canonical-common.py`。

完整原SKILL说明保存在 [canonical-skill.md](references/canonical-skill.md)，对应完整包，供审计与原工作流参考。里面的PDF/ZIP恢复、完整679资产核对和Obsidian插件操作需要完整包，不能在本受限包中宣称这些资产存在。其余阅读命令和原全书文字保持可用。本包不含原PDF/交付ZIP分块、字体及Obsidian插件二进制，完整包逐字节保存它们。安装入口与平台限制见 [安装说明](references/installation.md)。
'''


def entries_for_unit(root: Path, unit: dict, acceptance: dict) -> tuple[list[dict], dict]:
    skill = root / SKILL_REL
    c = load(skill / "references/catalog.json")
    prefix = SKILL_REL + "/"
    all_names = tracked(root)
    names = [name[len(prefix):] for name in all_names if name.startswith(prefix)]
    selected = set()
    for relative in names:
        if relative.startswith(("references/", "scripts/")) or relative.startswith(("assets/web-snapshots/", "assets/supplements/")) or relative == "assets/preservation-manifest.json":
            selected.add(relative)
        elif relative.startswith(c["book_root"] + "/") and not relative.endswith((".png", ".ttf", ".bin")):
            # Every original book-side textual/vector file, including audit/source metadata.
            selected.add(relative)
    pages = [page for page in c["pages"] if page["unit_id"] == unit["id"]]
    figures = [fig for fig in c["figures"] if fig["unit_id"] == unit["id"]]
    selected.update(page["scan_path"] for page in pages)
    selected.update(fig["path"] for fig in figures)
    if any(relative not in names for relative in selected):
        raise ValueError("Selected cloud source is untracked; checkpoint the final source first")
    required = {f"references/study/{u['id']}.md" for u in c["units"]}
    required |= {f"references/study-evidence/{u['id']}.json" for u in c["units"]}
    if not required.issubset(selected):
        raise ValueError("Cloud package must include all 37 completed study and review records")
    name = "read-xuexiguan-" + unit["id"]
    selected.remove("scripts/common.py")
    selected.discard("scripts/platform_package.py")
    selected.discard("references/canonical-skill.md")
    entries = [encoded_entry(skill, relative) for relative in sorted(selected)]
    entries += [bytes_entry("SKILL.md", cloud_skill(name, unit)),
                {"path": "references/canonical-skill.md", "source": skill / "SKILL.md",
                 "source_relative": SKILL_REL + "/SKILL.md"},
                {"path": "scripts/canonical-common.py", "source": skill / "scripts/common.py",
                 "source_relative": SKILL_REL + "/scripts/common.py"},
                bytes_entry("scripts/common.py", CLOUD_COMMON),
                bytes_entry("scripts/platform_package.py", PLATFORM_CHECK)]
    metadata = {"schema": "capacity-bounded-book-skill/1", "skill_name": name,
                "unit_id": unit["id"], "unit_title": unit["title"],
                "full_original_canonical_release": False,
                "complete_text_in_every_package": {"pages": 350, "units": 37,
                  "source_segments": 1055, "old_annotations": 37,
                  "new_study_units": 37, "original_markdown_notes": 56,
                  "original_excalidraw_markdown": 4, "complete_scene_json": 4},
                "original_visual_scope": {"pdf_pages": [p["pdf_page"] for p in pages],
                  "scan_files": [p["scan_path"] for p in pages],
                  "figure_ids": [f["id"] for f in figures],
                  "figure_files": [f["path"] for f in figures]},
                "canonical_only_binary_resources": ["original complete PDF parts", "original complete delivery ZIP parts", "original fonts", "Obsidian plugin files and vault configuration"],
                "full_release_url": "https://github.com/1235357/xuexiguan-agent-skill/releases/tag/v" + load(root / "package.json")["version"],
                "current_text_layer": "visually_proofread_transcription",
                "gzip_is_reversible_source_storage": True,
                "max_uncompressed_bytes": BUDGET,
                "request_selection": "Each uploaded Skill is below the official 30 MB uncompressed upload limit. Claude API allows at most 20 Skills per request; select only needed units. The official upload limit is per Skill, not a documented combined-request byte limit. Do not load all 37 image packages into one request.",
                "acceptance_evidence": acceptance,
                "acceptance_source_artifacts": "Complete source artifacts at references/acceptance/; each accepted answer records an answer_skill_path and the exact original answer file SHA-256.",
                "hosted_import_tested": False,
                "semantic_truth_certified": False}
    entries.append(bytes_entry("platform-package.json", json.dumps(metadata, ensure_ascii=False, indent=2) + "\n"))
    interface = f'''interface:
  display_name: "学习观 · {unit['id']}"
  short_description: "全书完整原文、逐段带读、前后依赖与分章原页视觉证据"
  default_prompt: "Use ${name} to read the full source and chapter dependencies before applying the author's reasoning."
'''
    entries.append(bytes_entry("agents/openai.yaml", interface))
    return entries, metadata


def build(root: Path, output: Path) -> dict:
    commit = committed_checkpoint(root)
    skill = root / SKILL_REL
    acceptance = acceptance_gate(skill)
    acceptance["visual_proofreading"] = proofreading_gate(skill)
    catalog = load(skill / "references/catalog.json")
    version = load(root / "package.json")["version"]
    result, page_ids, figure_ids = [], [], []
    for unit in catalog["units"]:
        entries, metadata = entries_for_unit(root, unit, acceptance)
        row = write_archive(output / f"read-xuexiguan-{unit['id']}-cloud-skill.zip",
            metadata["skill_name"], entries,
            {"kind": "cloud-skill", "version": version,
             "max_uncompressed_bytes": BUDGET,
             "source_repository": "https://github.com/1235357/xuexiguan-agent-skill",
             "source_commit": commit, "source_provenance": source_provenance(root), "unit_id": unit["id"],
             "gzip_is_reversible_source_storage": True})
        row["unit_id"] = unit["id"]
        row["scan_pages"] = metadata["original_visual_scope"]["pdf_pages"]
        row["figure_ids"] = metadata["original_visual_scope"]["figure_ids"]
        result.append(row)
        page_ids.extend(row["scan_pages"])
        figure_ids.extend(row["figure_ids"])
        print(json.dumps({"unit_id": unit["id"], "files_verified": row["files_verified"],
                          "uncompressed_bytes": row["uncompressed_bytes"]}, ensure_ascii=False), flush=True)
    if sorted(page_ids) != list(range(1, 351)) or set(figure_ids) != {f["id"] for f in catalog["figures"]} or len(figure_ids) != 83:
        raise ValueError("Cloud collection does not cover every original scan and figure exactly once")
    if committed_checkpoint(root) != commit:
        raise ValueError("The committed source changed during cloud release construction")
    report = {"schema": "cloud-skill-collection/1", "version": version,
              "source_commit": commit, "source_provenance": source_provenance(root), "packages": result, "package_count": 37,
              "every_package_contains_complete_book_text": True,
              "all_original_scans_covered_once": 350,
              "all_original_figure_crops_covered_once": 83,
              "every_archive_entry_sha256_verified": True,
              "strict_uncompressed_byte_budget": BUDGET,
              "maximum_actual_uncompressed_bytes": max(r["uncompressed_bytes"] for r in result),
              "acceptance_evidence": acceptance, "hosted_import_tested": False,
              "semantic_truth_certified": False}
    atomic_text(output / "cloud-release-assets.json", json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    atomic_text(output / "CLOUD-SHA256SUMS.txt", "".join(f"{r['sha256']}  {r['file']}\n" for r in result))
    return report


def proofreading_gate(skill: Path) -> dict:
    """Require actual page/patch evidence and its complete activated projection."""
    active = skill / "references/proofread/active.json"
    if not active.is_file() or load(active).get("complete") is not True:
        raise ValueError("A complete current proofreading layer is required for release")
    source_repository = skill.parents[1]
    result = subprocess.run([sys.executable, str(source_repository / "tools/compile_proofread.py"),
        "--require-complete"], capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError("Actual visual proofreading source gate failed: " + result.stdout + result.stderr)
    observed = json.loads(result.stdout)
    saved = load(skill / load(active)["report"])
    for key in ("passed", "pages_actually_compared", "missing_pages", "correction_counts", "corrections",
                "independent_reviews_pending", "unresolved_readings", "errors"):
        if observed.get(key) != saved.get(key):
            raise ValueError("Activated proofreading evidence is stale: " + key)
    if observed.get("passed") is not True or observed.get("pages_actually_compared") != 350:
        raise ValueError("Full current visual acceptance is absent")
    return observed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--verified-remote-commit", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    configure_remote_checkpoint(args.verified_remote_commit)
    root, output = args.root.resolve(), args.output.resolve()
    if output == root or root in output.parents:
        raise ValueError("Release output must remain outside the repository")
    report = build(root, output)
    print(json.dumps({k: v for k, v in report.items() if k != "packages"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
