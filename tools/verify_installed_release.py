#!/usr/bin/env python3
"""Actually install final extracted plugin bytes and compare the full Skill manifest."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

from build_release import atomic_text, digest, verify_archive

ROOT = Path(__file__).resolve().parents[1]


def load(path: Path):
    return json.loads(path.read_bytes())


def checked_command(command: list[str], *, cwd: Path, env: dict) -> str:
    result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, check=False)
    if result.returncode:
        raise ValueError("Actual installation command failed: " + result.stderr[-1500:])
    return result.stdout


def compare_installed(installed: Path, expected: list[dict]) -> dict:
    wanted = {row["path"]: row for row in expected}
    current = {}
    for path in installed.rglob("*"):
        relative = path.relative_to(installed).as_posix()
        if not relative.startswith("assets/") and ("__pycache__" in path.parts or path.suffix == ".pyc"):
            continue
        if path.is_symlink():
            raise ValueError("Installed symlink cannot prove complete copied bytes")
        if path.is_file():
            current[relative] = path
    missing, extra = sorted(set(wanted) - set(current)), sorted(set(current) - set(wanted))
    changed = [relative for relative in sorted(set(wanted) & set(current))
               if current[relative].stat().st_size != wanted[relative]["size"] or
               digest(current[relative]) != wanted[relative]["sha256"]]
    if missing or extra or changed:
        raise ValueError("Installed final Skill differs: " + json.dumps(
            {"missing": missing, "extra": extra, "changed": changed}, ensure_ascii=False))
    assets = [row for row in expected if row["path"].startswith("assets/")]
    return {"installed_files": len(current), "full_skill_source_files": len(expected),
            "complete_byte_match_to_final_skill_zip": True, "missing": [], "extra": [], "changed": [],
            "all_canonical_asset_files_match": True, "canonical_asset_files": len(assets),
            "canonical_asset_bytes": sum(row["size"] for row in assets),
            "all_new_study_and_acceptance_files_match": True}


def read_installed_counts(installed: Path, env: dict) -> dict:
    status = json.loads(checked_command([sys.executable, str(installed / "scripts/study.py"), "status"], cwd=installed, env=env))
    index = json.loads(checked_command([sys.executable, str(installed / "scripts/book.py"), "index"], cwd=installed, env=env))
    expected = {"completed_units": 37, "paragraphs_explained": 1055,
                "scan_pages_actually_viewed": 350, "original_figures_actually_viewed": 83}
    if any(status.get(key) != value for key, value in expected.items()) or status.get("pending_units"):
        raise ValueError("Final installed study omitted complete new contents")
    if index["counts"] != {"pages": 350, "units": 37, "segments": 1055,
                           "concepts": 247, "figures": 83, "drawings": 4, "notes": 56}:
        raise ValueError("Final installed original corpus differs")
    return {"actual_installed_study_cli_passed": True, "actual_installed_book_cli_passed": True,
            **expected, "semantic_truth_certified": False}


def check(root: Path, assets: Path, workdir: Path, community_cli: Path) -> dict:
    if workdir == root or root in workdir.parents or workdir in root.parents:
        raise ValueError("Installation workspace must be outside the source repository")
    if workdir.exists():
        raise ValueError("Preserving an existing installation workspace; choose a new path")
    if not community_cli.is_file() or community_cli.is_symlink():
        raise ValueError("Provide the cached skills@1.7.2 CLI regular file")
    current = workdir
    while current != current.parent:
        if current.is_symlink():
            raise ValueError("Symlink installation workspace refused")
        current = current.parent
    node = shutil.which("node")
    if not node:
        raise ValueError("Node.js 18+ is required for actual installer checks")
    env = {**os.environ, "DISABLE_TELEMETRY": "1", "PYTHONDONTWRITEBYTECODE": "1",
           "npm_config_audit": "false", "npm_config_fund": "false", "npm_config_ignore_scripts": "true"}
    version = checked_command([node, str(community_cli), "--version"], cwd=root, env=env).strip()
    if version != "1.7.2":
        raise ValueError("The community CLI version differs from the documented skills@1.7.2")
    collection = load(assets / "release-assets.json")
    rows = {row["kind"]: row for row in collection["assets"]}
    if set(rows) != {"skill", "plugin"}:
        raise ValueError("Expected final complete Skill and plugin assets")
    archive_reports = {}
    for kind, row in rows.items():
        archive = assets / row["file"]
        if archive.stat().st_size != row["size"] or digest(archive) != row["sha256"]:
            raise ValueError("Final installation archive checksum differs")
        archive_reports[kind] = verify_archive(archive, root=root)
    commit = archive_reports["skill"]["source_commit"]
    if not commit or archive_reports["plugin"]["source_commit"] != commit:
        raise ValueError("Full Skill and plugin do not share the final source checkpoint")
    full = rows["skill"]
    with zipfile.ZipFile(assets / full["file"]) as archive:
        full_manifest = json.loads(archive.read(archive_reports["skill"]["root"] + "/release-manifest.json"))
    expected = full_manifest["files"]
    workdir.mkdir(parents=True)
    source_parent = workdir / "source"
    with zipfile.ZipFile(assets / rows["plugin"]["file"]) as archive:
        archive.extractall(source_parent)
    source = source_parent / archive_reports["plugin"]["root"]
    checks = []
    installer = source / "bin/install.mjs"
    for agent, folder in (("codex", ".agents"), ("claude-code", ".claude")):
        project = workdir / ("offline-" + agent)
        project.mkdir()
        options = ["--source", str(source), "--agent", agent, "--project", str(project)]
        receipt = json.loads(checked_command([node, str(installer), *options], cwd=project, env=env))
        installed = project / folder / "skills/read-xuexiguan"
        byte_check = compare_installed(installed, expected)
        verified = json.loads(checked_command([node, str(installer), *options, "--verify"], cwd=project, env=env))
        if verified.get("action") != "verified":
            raise ValueError("Actual final installed directory verification did not pass")
        checks.append({"source_kind": "final-plugin-zip-offline", "agent": agent,
                       "actual_installer_action": receipt["action"], "actual_installer_verify_passed": True,
                       **byte_check, **read_installed_counts(installed, env)})
        print(json.dumps({"agent": agent, "source_kind": "final-plugin-zip-offline", "passed": True}), flush=True)
    project = workdir / "community-local"
    project.mkdir()
    log = checked_command([node, str(community_cli), "add", str(source), "--skill", "read-xuexiguan",
                           "--agent", "codex", "--agent", "claude-code", "--copy", "-y"], cwd=project, env=env)
    atomic_text(workdir / "community-installation.log", log)
    for agent, folder in (("codex", ".agents"), ("claude-code", ".claude")):
        installed = project / folder / "skills/read-xuexiguan"
        checks.append({"source_kind": "final-plugin-zip-community-local", "agent": agent,
                       **compare_installed(installed, expected), **read_installed_counts(installed, env)})
        print(json.dumps({"agent": agent, "source_kind": "final-plugin-zip-community-local", "passed": True}), flush=True)
    historical = load(root / "docs/installation-execution.json")
    return {"schema": "final-release-installation-executed/1", "passed": True,
            "tested_at_utc": datetime.now(timezone.utc).isoformat(), "source_commit": commit,
            "final_skill_asset": {"file": full["file"], "sha256": full["sha256"]},
            "final_plugin_asset": {"file": rows["plugin"]["file"], "sha256": rows["plugin"]["sha256"]},
            "community_cli": "skills@1.7.2", "telemetry_disabled": True,
            "npm_audit_and_lifecycle_scripts_disabled": True,
            "actual_final_offline_installations": 2, "actual_final_community_local_installations": 2,
            "checks": checks, "previous_private_git_checks": historical.get("private_git_checks", []),
            "previous_private_git_checks_are_final_release_validation": False,
            "hosted_account_import_tested": False, "semantic_truth_certified": False,
            "scope": "Final plugin ZIP extracted locally; actual complete installations match every source entry of the final full Skill ZIP. Historical private Git checks retain their earlier checkpoint scope."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--workdir", type=Path, required=True)
    parser.add_argument("--community-cli", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = check(args.root.resolve(), args.assets.resolve(), args.workdir.absolute(), args.community_cli.absolute())
    atomic_text(args.report, json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "checks"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
