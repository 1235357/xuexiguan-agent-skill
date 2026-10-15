#!/usr/bin/env python3
"""Explicit real official-source acceptance; no missing-source skips or downloads."""
import argparse,hashlib,json,stat,subprocess,sys,tempfile,zipfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
EXPECTED_SHA='66dce7b1b0e9cf85527fc27943ec4de2eeaeb27d3a414169a32500941cc6d85e'
EXPECTED_INVENTORY='b9d6b8a51acc4615cbf27ee960ef3e499c7c96c0cb03033be36fb30e3428a672'
PREFIX='skills/read-xuexiguan/'


def verify(source):
    if not source.is_file() or source.is_symlink():raise ValueError('Missing regular official source')
    if source.stat().st_size!=10155619 or hashlib.sha256(source.read_bytes()).hexdigest()!=EXPECTED_SHA:raise ValueError('Official source identity differs')
    # Independent expected mapping: does not call the production adapter/helpers.
    with zipfile.ZipFile(source) as z:
        if len(z.infolist())!=2151 or z.testzip() is not None:raise ValueError('Official source ZIP differs')
        expected={}
        for item in z.infolist():
            if not item.filename.startswith('read-xuexiguan/') or item.is_dir():raise ValueError('Source layout differs')
            expected['skills/'+item.filename]=z.read(item)
    lock=json.loads((ROOT/'packaging/source-lock.json').read_text())
    for row in lock['overlays']:
        path=ROOT/'packaging/chatgpt-overlay'/row['path'];raw=path.read_bytes()
        if len(raw)!=row['size'] or hashlib.sha256(raw).hexdigest()!=row['sha256']:raise ValueError('Overlay differs')
        if row['path'] in expected:raise ValueError('Overlay collision')
        expected[row['path']]=raw
    if len(expected)!=2154:raise ValueError('Full file count differs')
    skills={p[len(PREFIX):]:raw for p,raw in expected.items() if p.startswith(PREFIX)}
    rows=sorted([[p,len(raw),hashlib.sha256(raw).hexdigest()] for p,raw in skills.items()],key=lambda x:x[0].encode('utf-8'))
    inv=(json.dumps(rows,ensure_ascii=False,separators=(',',':'))+'\n').encode()
    if len(skills)!=2152 or hashlib.sha256(inv).hexdigest()!=EXPECTED_INVENTORY:raise ValueError('Independent skill inventory differs')
    catalog=json.loads(skills['references/catalog.json'])
    current=json.loads(skills['references/proofread/catalog.json'])
    if len(catalog['segments'])!=1055 or len(current['units'])!=37 or len(current['pages'])!=350:raise ValueError('Coverage differs')
    for unit in current['units']:
        if unit['text_path'] not in skills or unit['annotation_path'] not in skills:raise ValueError('Unit source path missing')
    for page in current['pages']:
        if page['text_path'] not in skills:raise ValueError('Page source path missing')
    reports=[]
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        for target in ('chatgpt-plugin','standalone-skill'):
            prior=None
            wanted={}
            if target=='chatgpt-plugin':
                wanted=dict(expected)
                for p in ('plugin.json','.codex-plugin/plugin.json'):
                    meta=json.loads(wanted[p]);meta['version']='2.0.5'
                    wanted[p]=(json.dumps(meta,ensure_ascii=False,indent=2)+'\n').encode()
            else:wanted={'read-xuexiguan/'+p:raw for p,raw in skills.items()}
            for repetition in (1,2):
                output=root/(target+str(repetition))
                command=[sys.executable,str(ROOT/'tools/build_whole_book_distribution.py'),'--official-skill-archive',str(source),'--output',str(output),'--target',target]
                result=subprocess.run(command,capture_output=True,text=True,timeout=60)
                if result.returncode:raise ValueError('Production CLI failed')
                report=json.loads(result.stdout);archive=output/report['file']
                with zipfile.ZipFile(archive) as z:
                    if z.testzip() is not None or set(z.namelist())!=set(wanted):raise ValueError('Independent output set or CRC differs')
                    for name,raw in wanted.items():
                        if z.read(name)!=raw:raise ValueError('Independent output bytes differ')
                        info=z.getinfo(name)
                        if stat.S_IMODE(info.external_attr>>16)!=0o644 or info.date_time!=(2026,10,15,0,0,0):raise ValueError('Output metadata policy differs')
                actual=hashlib.sha256(archive.read_bytes()).hexdigest()
                if report['sha256']!=actual or report['hosted_import_tested'] is not False:raise ValueError('Misleading output report')
                if prior is not None and actual!=prior:raise ValueError('Same-runtime repeat build differs')
                prior=actual;reports.append({'target':target,'repeat':repetition,'files':len(wanted),'sha256':actual})
    return {'official_source_verified':True,'independent_full_mapping_verified':True,'skill_files':2152,'plugin_files':2154,'units':37,'pages':350,'segments':1055,'same_runtime_repeat_builds_verified':True,'builds':reports,'web_import_verified':False,'cross_runtime_compressed_identity_claimed':False}


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--official-skill-archive',required=True,type=Path);a=p.parse_args()
    try:result=verify(a.official_skill_archive)
    except (ValueError,KeyError,OSError,zipfile.BadZipFile,subprocess.TimeoutExpired) as error:
        raise SystemExit('Official integration failed: '+type(error).__name__)
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
