import asyncio,json,sys,csv
from pathlib import Path
sys.path.insert(0,'/home/thaitoan/projects/ai-livestream-sales-agent-week8')
from tests.test_comment_http import CommentHTTPTests
ROOT=Path('/home/thaitoan/projects/ai-livestream-sales-agent-week8')
async def run():
 t=CommentHTTPTests();await t.asyncSetUp()
 rows=[]
 try:
  headers={'Authorization':'Bearer offline-fixture-token'};t.app['comment_api_token']='offline-fixture-token'
  r=await t.client.post('/api/comment-controls',json={'sessionid':'http-session','action':'pause_processing'},headers=headers)
  assert r.status==200
  payload=json.loads((ROOT/'tests/week7/comments_week7.json').read_text())[1];payload['sessionid']='http-session'
  samples=[('V7-01',payload,202,'accepted'),('V7-02',dict(payload),200,'duplicate'),('V7-03',dict(payload,comment_id='V7-03-SAME-TEXT'),202,'accepted'),('V7-04',dict(payload,comment_id='V7-04-EMPTY',text=' '),400,'invalid'),('V7-05',dict(payload,comment_id='V7-05-TOOLONG',text='x'*501),400,'invalid'),('V7-06',{k:v for k,v in payload.items() if k!='comment_id'},400,'invalid')]
  first=None
  for cid,p,status,expected in samples:
   r=await t.client.post('/api/comments',json=p,headers=headers);body=await r.json();data=body.get('data',{})
   assert r.status==status,(cid,r.status)
   if status<300: assert data.get('status')==expected,(cid,data)
   else: assert body.get('code')==400 and body.get('msg'),(cid,body)
   if cid=='V7-01': first=data['request_id']
   if cid=='V7-02': assert data['request_id']==first
   rows.append({'case_id':cid,'http_status':r.status,'status':data.get('status','invalid'),'request_id':data.get('request_id',''),'offline_http_verdict':'passed','audio_result':'not_observed' if status<300 else 'not_applicable','mode':'real local HTTP; processor/avatar test doubles'})
  assert len(t.received)==0
 finally: await t.asyncTearDown()
 out=ROOT/'reports/week8/integration-20261204'
 with (out/'week7-input-offline-http.csv').open('w',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
 print('6/6 Quynh input cases passed through real local HTTP, paused fake pipeline; no LLM/TTS/audio.')
asyncio.run(run())
