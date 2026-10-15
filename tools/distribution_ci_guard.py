"""Validate exact same-repository CI context and sparse worktree; read-only."""
import json,os,re,subprocess
from pathlib import Path

REPOSITORY='1235357/xuexiguan-agent-skill'
REPO_ID=1412664558
BRANCH='fix/chatgpt-plugin-distribution-20261015'
SELECTED={'tools','docs','packaging','.github'}


def repo_ok(repo):
    return isinstance(repo,dict) and repo.get('full_name')==REPOSITORY and type(repo.get('id')) is int and repo['id']==REPO_ID and repo.get('private') is True


def validate_event(name,event,ref,sha):
    if not repo_ok(event.get('repository')):raise ValueError('Repository ineligible')
    if name=='push':
        if ref!='refs/heads/'+BRANCH:raise ValueError('Push branch ineligible')
        tested=sha
    elif name=='pull_request':
        if event.get('action') not in ('opened','synchronize','reopened','ready_for_review'):raise ValueError('PR event ineligible')
        pr=event['pull_request'];head=pr['head'];base=pr['base']
        if base.get('ref')!='main' or head.get('ref')!=BRANCH or not repo_ok(head.get('repo')) or not repo_ok(base.get('repo')):
            raise ValueError('PR repository or branch ineligible')
        tested=head.get('sha','')
    else:raise ValueError('Event ineligible')
    if not isinstance(tested,str) or not re.fullmatch('[0-9a-f]{40}',tested):raise ValueError('Invalid tested SHA')
    return tested


def validate_worktree(root,expected_sha):
    actual=subprocess.check_output(['git','rev-parse','HEAD'],cwd=root,text=True).strip()
    if actual!=expected_sha:raise ValueError('Checkout SHA differs')
    raw=subprocess.check_output(['git','ls-files','-z','--cached'],cwd=root)
    present=[]
    for item in raw.split(b'\0'):
        if not item:continue
        rel=item.decode('utf-8');p=root/rel
        if not p.exists() and not p.is_symlink():continue
        if len(Path(rel).parts)<2 or Path(rel).parts[0] not in SELECTED:
            raise ValueError('Unexpected tracked worktree file')
        if p.is_symlink():raise ValueError('Worktree symlink refused')
        present.append(rel)
    if not present:raise ValueError('Empty selected worktree')
    return actual


def require_success(structural,source):
    if structural!='success' or source!='success':raise ValueError('Required validation did not succeed')


def main():
    event=json.loads(Path(os.environ['GITHUB_EVENT_PATH']).read_text())
    tested=validate_event(os.environ['GITHUB_EVENT_NAME'],event,os.environ['GITHUB_REF'],os.environ['GITHUB_SHA'])
    actual=validate_worktree(Path.cwd(),tested)
    print(json.dumps({'event':os.environ['GITHUB_EVENT_NAME'],'tested_sha':actual,'pr_head_sha':event.get('pull_request',{}).get('head',{}).get('sha')}))
if __name__=='__main__':
    try:main()
    except (KeyError,ValueError,OSError,subprocess.SubprocessError):raise SystemExit('CI context/worktree validation failed')
