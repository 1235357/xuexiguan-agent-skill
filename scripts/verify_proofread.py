"""Verify full-source composition and actual CLI agreement of the accepted layer."""
import argparse, hashlib, json, subprocess, sys, tempfile
from pathlib import Path
from types import SimpleNamespace
from common import ROOT, catalog, reading_catalog, checked_path, load_json, read_utf8
from book import execute
from understanding import make_plan, reading_plan

def run():
    old, data = catalog(), reading_catalog()
    if data.get('text_layer') != 'visually_proofread_transcription':
        raise ValueError('No accepted proofreading layer is active')
    report=load_json(ROOT/'references/proofread/report.json')
    if not report['passed'] or report['pages_actually_compared']!=350:
        raise ValueError('Full visual acceptance is absent')
    if [p['pdf_page'] for p in data['pages']]!=list(range(1,351)):
        raise ValueError('Page coverage differs')
    for kind in ('units','segments'):
        if [x['id'] for x in data[kind]] != [x['id'] for x in old[kind]]:
            raise ValueError('Source identities omitted or reordered: '+kind)
    for kind in ('figures','drawings','notes','concepts'):
        if data[kind]!=old[kind]:raise ValueError('Original identity changed: '+kind)
    for p,q in zip(data['pages'],old['pages']):
        for key in ('pdf_page','unit_id','scan_path','scan_sha256'):
            if p[key]!=q[key]:raise ValueError('Scan identity changed')
        if p['prior_text_path']!=q['text_path'] or p['prior_text_sha256']!=q['text_sha256']:
            raise ValueError('Historical provenance differs')
        if hashlib.sha256(checked_path(p['text_path']).read_bytes()).hexdigest()!=p['text_sha256']:
            raise ValueError('Page bytes differ')
        if execute(SimpleNamespace(command='page',number=p['pdf_page']),data)['text']!=read_utf8(p['text_path']):
            raise ValueError('Page route differs')
    if reading_plan()!=make_plan(data):raise ValueError('Understanding plan is stale')
    index=load_json(ROOT/'references/proofread/study-index.json');seen=[];calls=0
    for u in data['units']:
        body=read_utf8(u['text_path'])
        expected='\n\n'.join(read_utf8(p['text_path']) for p in data['pages'] if p['unit_id']==u['id'])
        if body!=expected or hashlib.sha256(body.encode()).hexdigest()!=u['text_sha256']:
            raise ValueError('Complete unit differs: '+u['id'])
        segments=[s for s in data['segments'] if s['unit_id']==u['id']]
        if segments[0]['start_char']!=0 or segments[-1]['end_char']!=len(body):
            raise ValueError('Source boundaries omit text')
        if any(a['end_char']!=b['start_char'] for a,b in zip(segments,segments[1:])):
            raise ValueError('Source spans have gaps or overlap')
        route=next(r for r in index['units'] if r['unit_id']==u['id'])
        study=load_json(checked_path(route['data_path']))
        rendered=read_utf8(route['path']); rendered_cursor=0
        if study['current_proofreading']['complete'] is not True:
            raise ValueError('Current study status is incomplete')
        if [s['segment_id'] for s in study['segments']]!=[s['id'] for s in segments]:
            raise ValueError('Study segment identities differ')
        for s,r in zip(segments,study['segments']):
            text=body[s['start_char']:s['end_char']]
            if r['original_text']!=text or execute(SimpleNamespace(command='segment',segment=s['id'],context=0),data)['text']!=text:
                raise ValueError('Segment or study route differs: '+s['id'])
            anchor='【书籍原文 · 完整原段】\n\n'+text+'\n\n'
            position=rendered.find(anchor,rendered_cursor)
            if position<0:
                raise ValueError('Rendered study source missing or reordered: '+s['id'])
            rendered_cursor=position+len(anchor)
            if rendered.find(r['explanation'],rendered_cursor)<0:
                raise ValueError('Rendered study explanation differs: '+s['id'])
            seen.append(s['id'])
        for script,args in [('book.py',['chapter',u['id'],'--json']),('study.py',['chapter',u['id'],'--json']),('understanding.py',['packet',u['id'],'--with-prior-definitions','--json'])]:
            proc=subprocess.run([sys.executable,'-B',str(ROOT/'scripts'/script),*args],capture_output=True,encoding='utf-8',cwd=tempfile.gettempdir())
            if proc.returncode:raise ValueError(proc.stderr)
            result=json.loads(proc.stdout)
            actual='\n\n'.join(p['text'] for p in result['pages']) if script=='book.py' else ''.join(s['original_text'] for s in result['segments']) if script=='study.py' else ''.join(s['complete_original_text'] for s in result['source_blocks'])
            if actual!=body:raise ValueError('Actual CLI differs: '+script+'/'+u['id'])
            for block in result.get('earlier_definition_source_blocks',[]):
                source=block['source']
                if block['complete_original_text']!=read_utf8(source['unit_text_path'])[source['start_char']:source['end_char']]:
                    raise ValueError('Earlier-definition route differs')
            calls+=1
    if seen!=[s['id'] for s in data['segments']]:raise ValueError('Source IDs differ')
    return {'status':'PASS','pages':350,'units':37,'segments':len(seen),'figures':len(data['figures']),
            'complete_chapter_cli_calls':calls,'all_reading_routes_agree':True,
            'boundary':'Byte composition, complete source coverage and actual CLI consistency; visual correctness relies on separately preserved page and independent review records.'}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report',type=Path);a=p.parse_args()
    try:
        report=run()
        if a.report:a.report.parent.mkdir(parents=True,exist_ok=True);a.report.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
        print(json.dumps(report,ensure_ascii=False,indent=2))
    except (ValueError,OSError,KeyError) as e:p.exit(1,str(e)+'\n')
