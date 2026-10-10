"""Compare every committed local byte with GitHub's complete remote Git tree.

Uses Git blob identities computed from raw working-tree bytes, not filename
counts. A report records the exact commit verified; write it outside the repo
or understand that committing the report creates a new commit to verify.
Credentials are read in memory and never printed or written into the repo.
"""
import argparse
from datetime import datetime, timezone
import hashlib
from http.client import IncompleteRead
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def credential(path):
    if path:
        values=re.findall(r"(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)",path.read_text(encoding="utf-8-sig"))
        if len(values)!=1:
            raise ValueError("Expected one credential in the selected external file")
        return values[0]
    value=os.environ.get("GITHUB_TOKEN")
    if not value:
        raise ValueError("Supply an external credential file or GITHUB_TOKEN")
    return value


def fetch(endpoint,token):
    request=Request("https://api.github.com"+endpoint,headers={"Authorization":"Bearer "+token,
        "Accept":"application/vnd.github+json","X-GitHub-Api-Version":"2022-11-28",
        "User-Agent":"xuexiguan-lossless-verifier"})
    last = None
    for attempt in range(3):
        try:
            with urlopen(request,timeout=45) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code not in (429,500,502,503,504):
                raise
            last = exc
        except (IncompleteRead, URLError, TimeoutError) as exc:
            last = exc
    raise ValueError("GitHub response incomplete after three read attempts") from last


def git_blob_id(path):
    size=path.stat().st_size
    sha=hashlib.sha1()
    sha.update(f"blob {size}\0".encode("ascii"))
    with path.open("rb") as stream:
        for block in iter(lambda:stream.read(1024*1024),b""):
            sha.update(block)
    return sha.hexdigest(),size


def verify(root,repository,ref,token):
    root=root.resolve()
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repository):
        raise ValueError("Use repository in owner/name form")
    head=subprocess.check_output(["git","rev-parse","HEAD"],cwd=root,text=True).strip()
    commit=fetch(f"/repos/{repository}/commits/{ref}",token)
    if commit["sha"]!=head:
        raise ValueError("Remote ref does not match the local HEAD")
    tree_sha=commit["commit"]["tree"]["sha"]
    tree=fetch(f"/repos/{repository}/git/trees/{tree_sha}?recursive=1",token)
    if tree.get("truncated"):
        raise ValueError("Remote tree listing was truncated; cannot claim complete verification")
    remote={row["path"]:row for row in tree["tree"] if row["type"]=="blob"}
    raw=subprocess.check_output(["git","ls-tree","-r","-z","--full-tree","HEAD"],cwd=root)
    entries={}
    for record in raw.split(b"\0"):
        if not record:continue
        metadata,name=record.split(b"\t",1)
        mode,kind,sha=metadata.decode("ascii").split()
        if kind!="blob" or mode=="120000":
            raise ValueError("Unexpected non-file or symlink in proposed payload")
        entries[name.decode("utf-8")]={"mode":mode,"sha":sha}
    if set(entries)!=set(remote):
        raise ValueError("Remote and local complete file sets differ")
    total=0;largest=0
    for name,item in entries.items():
        path=(root/name).resolve()
        if root not in path.parents:
            raise ValueError("File escapes repository root")
        sha,size=git_blob_id(path)
        if sha!=item["sha"] or sha!=remote[name]["sha"] or size!=remote[name].get("size") or item["mode"]!=remote[name]["mode"]:
            raise ValueError("Remote, committed, or raw local file identity differs: "+name)
        if size>=100*1024*1024:
            raise ValueError("Individual file exceeds ordinary GitHub limit")
        total+=size;largest=max(largest,size)
    return {"schema":"xuexiguan-remote-verification/1","status":"PASS",
            "repository":repository,"ref":ref,"verified_commit":head,"verified_tree":tree_sha,
            "verified_at_utc":datetime.now(timezone.utc).isoformat(),
            "files_verified":len(entries),"raw_bytes_verified":total,"largest_file_bytes":largest,
            "complete_remote_tree":True,"raw_local_equals_committed_equals_remote":True,
            "method":"Every raw file's Git blob SHA-1, size and mode equals the local commit and GitHub complete tree. Source SHA-256 verification and restoration tests are separate bundled reports.",
            "boundary":"Remote delivery integrity, not visual proofreading or semantic mastery."}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--repository",default="1235357/xuexiguan-agent-skill")
    parser.add_argument("--ref",default="main")
    parser.add_argument("--credential-file",type=Path)
    parser.add_argument("--report",type=Path)
    args=parser.parse_args()
    try:
        report=verify(args.repo_root,args.repository,args.ref,credential(args.credential_file))
        if args.report:
            args.report.parent.mkdir(parents=True,exist_ok=True)
            args.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
        print(json.dumps(report,ensure_ascii=False,indent=2))
    except HTTPError as exc:
        parser.exit(1,f"Remote verification HTTP status {exc.code}\n")
    except (OSError,ValueError,KeyError,URLError,subprocess.CalledProcessError) as exc:
        parser.exit(1,f"Remote verification failed: {exc}\n")


if __name__=="__main__":main()
