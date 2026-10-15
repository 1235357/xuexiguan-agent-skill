"""Hermetic event and actual local non-cone sparse checkout regressions."""
import copy,subprocess,tempfile,unittest
from pathlib import Path
import distribution_ci_guard as guard

class GuardTests(unittest.TestCase):
    def setUp(self):
        self.repo={'full_name':guard.REPOSITORY,'id':guard.REPO_ID,'private':True}
        self.sha='a'*40
        self.push={'repository':self.repo}
        self.pr={'repository':self.repo,'action':'synchronize','pull_request':{'base':{'ref':'main','repo':self.repo},'head':{'ref':guard.BRANCH,'repo':self.repo,'sha':self.sha}}}
    def test_exact_push(self):self.assertEqual(guard.validate_event('push',self.push,'refs/heads/'+guard.BRANCH,self.sha),self.sha)
    def test_exact_pr_head_not_merge(self):self.assertEqual(guard.validate_event('pull_request',self.pr,'refs/pull/1/merge','b'*40),self.sha)
    def test_other_event_rejected(self):
        for name in ('pull_request_target','workflow_run','workflow_dispatch','schedule'):
            with self.assertRaises(ValueError):guard.validate_event(name,self.push,'refs/heads/'+guard.BRANCH,self.sha)
    def test_wrong_push_branch_and_sha(self):
        for ref,sha in [('refs/heads/main',self.sha),('refs/heads/'+guard.BRANCH,'x;echo bad'),('refs/heads/'+guard.BRANCH,'A'*40)]:
            with self.assertRaises(ValueError):guard.validate_event('push',self.push,ref,sha)
    def test_pr_fork_null_public_wrongbranch(self):
        for mutation in ('fork','null','public','base','head','event'):
            e=copy.deepcopy(self.pr)
            if mutation=='fork':e['pull_request']['head']['repo']['id']=123
            if mutation=='null':e['pull_request']['head']['repo']=None
            if mutation=='public':e['repository']['private']=False
            if mutation=='base':e['pull_request']['base']['ref']='other'
            if mutation=='head':e['pull_request']['head']['ref']='other'
            if mutation=='event':e['action']='edited'
            with self.subTest(mutation=mutation),self.assertRaises(ValueError):guard.validate_event('pull_request',e,'',self.sha)
    def test_aggregate_requires_success(self):
        guard.require_success('success','success')
        for status in ('failure','cancelled','timed_out','skipped','',None):
            with self.assertRaises(ValueError):guard.require_success('success',status)
            with self.assertRaises(ValueError):guard.require_success(status,'success')
    def test_actual_sparse_noncone_excludes_root_and_other_trees(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            def git(*args,input=None):return subprocess.run(['git',*args],cwd=root,input=input,text=True,capture_output=True,check=True).stdout
            git('init','-q');git('config','user.name','Synthetic Fixture');git('config','user.email','fixture@example.invalid')
            fixtures={'large-unrelated.bin':b'x'*(2*1024*1024),'unrelated/tools/trap.txt':b'x','tools-extra/trap.txt':b'x','tools/ok.txt':b'a','docs/ok.txt':b'b','packaging/ok.txt':b'c','.github/workflows/test.yml':b'd'}
            for p,v in fixtures.items():(root/p).parent.mkdir(parents=True,exist_ok=True);(root/p).write_bytes(v)
            git('add','.');git('commit','-qm','Synthetic sparse fixture');sha=git('rev-parse','HEAD').strip()
            git('sparse-checkout','init','--no-cone');git('sparse-checkout','set','--no-cone','--stdin',input='/tools/**\n/docs/**\n/packaging/**\n/.github/**\n')
            self.assertFalse((root/'large-unrelated.bin').exists());self.assertFalse((root/'unrelated').exists());self.assertFalse((root/'tools-extra').exists())
            for p in ('tools/ok.txt','docs/ok.txt','packaging/ok.txt','.github/workflows/test.yml'):self.assertTrue((root/p).is_file())
            self.assertEqual(guard.validate_worktree(root,sha),sha)
            with self.assertRaises(ValueError):guard.validate_worktree(root,'0'*40)
            (root/'large-unrelated.bin').write_bytes(b'reappeared')
            with self.assertRaises(ValueError):guard.validate_worktree(root,sha)

class WorkflowContractTests(unittest.TestCase):
    def test_reviewed_workflow_constants(self):
        s=(Path(__file__).resolve().parents[1]/'.github/workflows/distribution-check.yml').read_text()
        self.assertEqual(s.count('sparse-checkout-cone-mode: false'),2)
        self.assertNotIn('filter:',s);self.assertNotIn('pull_request_target:',s);self.assertNotIn('workflow_run:',s)
        self.assertNotIn('upload-artifact',s);self.assertNotIn('secrets.',s);self.assertNotIn('continue-on-error',s)
        self.assertEqual(s.count('persist-credentials: false'),2)
        for p in ('/tools/**','/docs/**','/packaging/**','/.github/**'):self.assertEqual(s.count(p),2)
        for sha in ('3d3c42e5aac5ba805825da76410c181273ba90b1','5fda3b95a4ea91299a34e894583c3862153e4b97'):self.assertEqual(s.count('@'+sha),2)
        self.assertIn('test "$STRUCTURAL_RESULT" = success',s);self.assertIn('test "$SOURCE_RESULT" = success',s)
        self.assertIn('timeout 180s python tools/download_official_skill.py',s)

if __name__=='__main__':unittest.main()
