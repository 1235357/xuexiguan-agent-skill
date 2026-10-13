#!/usr/bin/env python3
"""Upload explicit Release assets, download and hash them, then publish.

Requires an external credential file; never records credentials in the repo.
The caller must explicitly authorize publication and supply already verified
artifacts. A draft stays private to its repository until all downloads match.
Existing tags and assets are reused only when their identities match exactly.
"""
from __future__ import annotations
import argparse
from datetime import datetime, timezone
import hashlib
import json
import mimetypes
from pathlib import Path
import re
import time
import zipfile
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener, urlopen

API = 'https://api.github.com'
HEADERS = {'Accept':'application/vnd.github+json',
 'X-GitHub-Api-Version':'2022-11-28','User-Agent':'verified-skill-release'}

def sha_file(path):
 h=hashlib.sha256()
 with path.open('rb') as stream:
  for block in iter(lambda:stream.read(1024*1024),b''):h.update(block)
 return h.hexdigest()

def credential(path):
 values=re.findall(r'(?:gh[pousr]_[A-Za-z0-9_]+|github_pat_[A-Za-z0-9_]+)',path.read_text(encoding='utf-8-sig'))
 if len(values)!=1:raise ValueError('External credential file must contain exactly one credential')
 return values[0]

def api(route,token,method='GET',value=None):
 data=None if value is None else json.dumps(value,ensure_ascii=False).encode()
 suffix=('&' if '?' in route else '?')+'fresh='+str(time.time_ns()) if method=='GET' else ''
 request=Request(API+route+suffix,data=data,method=method,
  headers={**HEADERS,'Authorization':'Bearer '+token,'Content-Type':'application/json'})
 with urlopen(request,timeout=90) as response:
  raw=response.read();return json.loads(raw) if raw else None

class SafeRedirect(HTTPRedirectHandler):
 def redirect_request(self,req,fp,code,msg,headers,newurl):
  redirected=super().redirect_request(req,fp,code,msg,headers,newurl)
  if redirected is not None and urlsplit(req.full_url).netloc!=urlsplit(newurl).netloc:
   for key in list(redirected.headers):
    if key.lower()=='authorization':del redirected.headers[key]
   for key in list(redirected.unredirected_hdrs):
    if key.lower()=='authorization':del redirected.unredirected_hdrs[key]
  return redirected

def downloaded_identity(asset,token):
 url=API+'/repos/'+asset['_repository']+'/releases/assets/'+str(asset['id'])+'?fresh='+str(time.time_ns())
 request=Request(url,headers={**HEADERS,'Accept':'application/octet-stream','Authorization':'Bearer '+token})
 h=hashlib.sha256();size=0
 with build_opener(SafeRedirect()).open(request,timeout=180) as response:
  if response.headers.get_content_type()=='application/json':raise ValueError('Asset download returned metadata rather than file bytes')
  for block in iter(lambda:response.read(1024*1024),b''):h.update(block);size+=len(block)
 return {'downloaded_bytes':size,'downloaded_sha256':h.hexdigest(),
  'downloaded_at_utc':datetime.now(timezone.utc).isoformat()}

def upload(release,path,token):
 endpoint=release['upload_url'].split('{',1)[0]+'?'+urlencode({'name':path.name})
 parsed=urlsplit(endpoint)
 if parsed.scheme!='https' or parsed.netloc!='uploads.github.com':raise ValueError('Unexpected GitHub upload host')
 # urllib honors the workspace HTTPS proxy and streams a readable file body.
 # Explicit Content-Length avoids chunked uploads and loading a GiB into RAM.
 with path.open('rb') as stream:
  request=Request(endpoint,data=stream,method='POST',headers={**HEADERS,
   'Authorization':'Bearer '+token,'Content-Type':mimetypes.guess_type(path.name)[0] or 'application/octet-stream',
   'Content-Length':str(path.stat().st_size)})
  with build_opener(SafeRedirect()).open(request,timeout=180) as response:
   if response.status not in (200,201):raise ValueError('GitHub asset upload HTTP '+str(response.status))
   return json.loads(response.read())

def save(path,value):
 path.parent.mkdir(parents=True,exist_ok=True);temp=path.with_suffix(path.suffix+'.tmp')
 temp.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf8');temp.replace(path)

def require_private_repository(repository, token):
 """Fail closed before any write or upload of the complete book delivery."""
 state=api('/repos/'+repository,token)
 if state.get('full_name','').casefold()!=repository.casefold() or state.get('private') is not True:
  raise ValueError('Complete book Release requires the exact repository to be verified private; no publication is allowed')
 return state

def publish(args):
 if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+',args.repository):raise ValueError('Use owner/repo')
 if not re.fullmatch(r'[0-9a-f]{40}',args.commit):raise ValueError('Supply exact packaged source commit')
 if not re.fullmatch(r'v[0-9]+\.[0-9]+\.[0-9]+(?:[-.][A-Za-z0-9.-]+)?',args.tag):raise ValueError('Supply a version tag')
 token=credential(args.credential_file)
 require_private_repository(args.repository,token)
 source=args.assets_dir.resolve()
 asset_list=json.loads((source/'release-assets.json').read_bytes())['assets']
 paths=[]
 for row in asset_list:
  name=row['file'];p=source/name
  if p.parent!=source or p.is_symlink() or not p.is_file():raise ValueError('Asset path is unsafe or missing')
  if p.stat().st_size!=row['size'] or sha_file(p)!=row['sha256']:raise ValueError('Local asset differs from verified manifest: '+name)
  if p.suffix=='.zip':
   with zipfile.ZipFile(p) as archive:
    manifests=[n for n in archive.namelist() if n.endswith('/release-manifest.json')]
    if len(manifests)!=1 or json.loads(archive.read(manifests[0])).get('source_commit')!=args.commit:raise ValueError('Packaged source commit differs from proposed tag: '+name)
  paths.append((p,row))
 for name in ['release-assets.json','SHA256SUMS.txt']:
  p=source/name
  if not p.is_file() or p.is_symlink():raise ValueError('Missing release integrity metadata')
  paths.append((p,{'file':name,'size':p.stat().st_size,'sha256':sha_file(p)}))
 if len({p.name for p,row in paths})!=len(paths) or any(row['size']>=2*1024**3 for p,row in paths):raise ValueError('Duplicate asset or GitHub per-asset limit exceeded')
 route='/repos/'+args.repository
 try:ref=api(route+'/git/ref/tags/'+quote(args.tag,safe=''),token)
 except HTTPError as exc:
  if exc.code!=404:raise
  ref=api(route+'/git/refs',token,'POST',{'ref':'refs/tags/'+args.tag,'sha':args.commit})
 if ref['object']['sha']!=args.commit or ref['object']['type']!='commit':raise ValueError('Existing tag differs from exact packaged commit')
 releases=api(route+'/releases?per_page=100',token)
 matches=[r for r in releases if r.get('tag_name')==args.tag or r.get('name')==args.title]
 if len(matches)>1:raise ValueError('Ambiguous existing release')
 body=args.body_file.read_text(encoding='utf8')
 release=matches[0] if matches else api(route+'/releases',token,'POST',
  {'tag_name':args.tag,'target_commitish':args.commit,'name':args.title,'body':body,'draft':True,'prerelease':False})
 if release['tag_name']!=args.tag:
  release=api(route+'/releases/'+str(release['id']),token,'PATCH',
   {'tag_name':args.tag,'target_commitish':args.commit,'name':args.title,'body':body})
 existing=api(route+'/releases/'+str(release['id'])+'/assets?per_page=100',token)
 remote={x['name']:x for x in existing}
 wanted={p.name for p,row in paths}
 if set(remote)-wanted:raise ValueError('Existing release contains unplanned assets; refusing to delete or silently publish')
 record={'schema':'verified-published-skill-release/1','repository':args.repository,
  'tag_name':args.tag,'packaged_source_commit':args.commit,'release_id':release['id'],
  'assets':[],'published':False,'boundary':'Asset download and source identity; host UI import and marketplace listing are separate checks.'}
 save(args.report,record)
 for path,row in sorted(paths,key=lambda pair:(pair[1]['size'],pair[0].name)):
  require_private_repository(args.repository,token)
  asset=remote.get(path.name)
  if asset is None:asset=upload(release,path,token)
  if asset.get('size')!=row['size']:raise ValueError('Server asset size differs: '+path.name)
  server_sha=asset.get('digest')
  if server_sha and server_sha!='sha256:'+row['sha256']:raise ValueError('Server asset digest differs: '+path.name)
  observed=downloaded_identity({**asset,'_repository':args.repository},token)
  if observed['downloaded_bytes']!=row['size'] or observed['downloaded_sha256']!=row['sha256']:raise ValueError('Actual release download differs: '+path.name)
  record['assets'].append({'file':path.name,'size':row['size'],'sha256':row['sha256'],
   'asset_id':asset['id'],'browser_download_url':asset['browser_download_url'],
   'server_digest':server_sha,**observed})
  save(args.report,record)
  print(json.dumps({'asset_verified':path.name,'bytes':row['size'],'assets_verified':len(record['assets'])}),flush=True)
 if args.publish and release.get('draft'):
  require_private_repository(args.repository,token)
  release=api(route+'/releases/'+str(release['id']),token,'PATCH',
   {'draft':False,'tag_name':args.tag,'name':args.title,'body':body,'make_latest':'true'})
 release=api(route+'/releases/'+str(release['id']),token)
 if release['tag_name']!=args.tag or (args.publish and release['draft']):raise ValueError('Release publication/tag verification failed')
 record.update({'published':not release['draft'],'release_url':release['html_url'],
  'published_at':release.get('published_at'),'verified_at_utc':datetime.now(timezone.utc).isoformat(),
  'all_explicit_assets_downloaded_and_sha256_verified':len(record['assets'])==len(paths)})
 save(args.report,record);print(json.dumps({k:v for k,v in record.items() if k!='assets'},ensure_ascii=False),flush=True)

def main():
 p=argparse.ArgumentParser(description=__doc__)
 for name in ['repository','tag','commit','title']:p.add_argument('--'+name,required=True)
 for name in ['assets-dir','body-file','credential-file','report']:p.add_argument('--'+name,type=Path,required=True)
 p.add_argument('--publish',action='store_true');args=p.parse_args()
 try:publish(args)
 except HTTPError as exc:p.exit(1,'GitHub HTTP '+str(exc.code)+'; draft remains unpublished if not already published\n')
 except (ValueError,OSError,KeyError,TimeoutError) as exc:p.exit(1,str(exc)+'\n')
if __name__=='__main__':main()
