#!/usr/bin/env python3
"""Read exact full originals followed by independently labelled interpretations."""
import argparse,json
from common import ROOT,load_json,checked_path,read_utf8
def main():
 p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True);status=sub.add_parser('status');ch=sub.add_parser('chapter');ch.add_argument('unit_id');ch.add_argument('--json',action='store_true');s=sub.add_parser('segment');s.add_argument('segment_id');s.add_argument('--json',action='store_true')
 for command in (status,ch,s):command.add_argument('--prior-transcription',action='store_true')
 a=p.parse_args();active=ROOT/'references/proofread/active.json';index_path='references/study-index.json'
 if active.is_file() and not a.prior_transcription:
  state=load_json(active);report=load_json(checked_path(state['report']))
  if state.get('complete') is not True or report.get('passed') is not True:raise ValueError('Active proofreading layer is incomplete')
  index_path=state['study_index']
 index=load_json(checked_path(index_path))
 if a.command=='status':print(json.dumps(index,ensure_ascii=False,indent=2));return
 uid=a.unit_id if a.command=='chapter' else a.segment_id.split('-s')[0];row=next((r for r in index['units'] if r['unit_id']==uid),None)
 if not row:raise ValueError('Unit not actually completed: '+uid)
 data=load_json(checked_path(row['data_path']))
 if a.command=='chapter':print(json.dumps(data,ensure_ascii=False,indent=2) if a.json else read_utf8(row['path']));return
 segment=next((r for r in data['segments'] if r['segment_id']==a.segment_id),None)
 if not segment:raise ValueError('Unknown source segment')
 if a.json:print(json.dumps(segment,ensure_ascii=False,indent=2))
 else:print('【书籍原文 · 完整原段】\n\n'+segment['original_text']+'\n\n【本轮带读 · 新增解释】\n\n'+segment['explanation']+'\n\n来源：'+', '.join(segment['source_citations']))
if __name__=='__main__':
 try:main()
 except (ValueError,KeyError,FileNotFoundError) as e:raise SystemExit(str(e))
