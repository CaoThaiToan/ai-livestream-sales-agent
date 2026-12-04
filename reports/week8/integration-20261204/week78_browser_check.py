from playwright.sync_api import sync_playwright, expect
from pathlib import Path
import json
out=Path('/home/thaitoan/projects/ai-livestream-sales-agent-week8/reports/week8/integration-20261204')
state={'sessionid':'browser-test','intake_paused':False,'processing_paused':False,'blocked':False,'cleanup_error':None,'active':None,'waiting':[],'recent':[],'queue_limit':10}
posts=[]
def api(route):
 req=route.request
 if req.headers.get('authorization')!='Bearer browser-fixture-token':
  route.fulfill(status=401,json={'code':401});return
 if '/api/comment-queue' in req.url: data=state
 elif '/api/comments' in req.url:
  payload=req.post_data_json; posts.append(payload)
  duplicate=any(p['comment_id']==payload['comment_id'] for p in posts[:-1])
  if not duplicate: state['waiting'].append(dict(payload,request_id='req-'+str(len(posts)),status='waiting'))
  data={'status':'duplicate' if duplicate else 'accepted','request_id':'req-1','record_status':'waiting'}
 else:
  payload=req.post_data_json; action=payload['action']
  if action.endswith('_intake'): state['intake_paused']=action.startswith('pause')
  elif action.endswith('_processing'): state['processing_paused']=action.startswith('pause')
  elif action=='cancel_waiting':
   record=next(r for r in state['waiting'] if r['request_id']==payload['request_id'])
   state['waiting'].remove(record); record['status']='cancelled'; state['recent'].insert(0,record)
  elif action=='stop_speaking': state['active']=None
  data={'status':'ok'}
 route.fulfill(json={'code':0,'data':data})
with sync_playwright() as p:
 browser=p.chromium.launch(executable_path='/usr/bin/google-chrome',headless=True,args=['--no-sandbox'])
 page=browser.new_page(viewport={'width':390,'height':844})
 errors=[];page.on('pageerror',lambda err:errors.append(str(err)))
 page.route('**/api/**',api)
 page.goto('http://127.0.0.1:8128/comments.html');page.wait_for_load_state('networkidle')
 page.locator('#sessionid').fill('browser-test');page.locator('#token').fill('browser-fixture-token')
 page.get_by_role('button',name='Kết nối SID',exact=True).click()
 expect(page.locator('#connection-status')).to_contain_text('Đã kết nối SID')
 hostile='<img src=x onerror=window.injected=1>'
 page.locator('#comment').fill(hostile);page.locator('#send').click()
 expect(page.locator('#waiting')).to_contain_text(hostile)
 assert page.locator('#waiting img').count()==0 and page.evaluate('window.injected') is None
 original=posts[0];page.locator('#comment').fill('edited after first send');page.locator('#replay').click()
 expect(page.locator('#send-status')).to_contain_text('Đã có bình luận này')
 assert posts[1]==original
 page.locator('#pause-intake').click();expect(page.locator('#pause-intake')).to_have_text('Tiếp tục nhận')
 page.locator('#pause-intake').click();expect(page.locator('#pause-intake')).to_have_text('Tạm ngừng nhận')
 page.locator('#pause-processing').click();expect(page.locator('#pause-processing')).to_have_text('Tiếp tục xử lý')
 page.locator('#pause-processing').click();expect(page.locator('#pause-processing')).to_have_text('Tạm ngừng xử lý')
 page.get_by_role('button',name='Hủy mục chờ này').click();expect(page.locator('#recent')).to_contain_text('Đã hủy')
 state['active']={'request_id':'active-test','status':'enqueued','text':'M220 giá bao nhiêu?','answer':'M220 giá 299.000 đồng.','product_ids':['SP001'],'agent_status':'ok'}
 expect(page.locator('#active')).to_contain_text('Đang chuẩn bị phát audio',timeout=5000)
 for width in [320,390,1280]:
  page.set_viewport_size({'width':width,'height':900})
  assert page.evaluate('document.documentElement.scrollWidth<=innerWidth'),f'overflow at{width}'
  page.screenshot(path=str(out/f'browser-mocked-api-{width}.png'),full_page=True)
 page.get_by_role('button',name='Dừng lượt đang nói này').click();expect(page.locator('#active')).to_contain_text('Chưa có lượt đang chạy')
 assert page.evaluate('Object.keys(localStorage).length')==0
 page.locator('#disconnect').click();expect(page.locator('#token')).to_have_value('')
 assert 'browser-fixture-token' not in page.url
 nojs=browser.new_page(java_script_enabled=False)
 nojs.goto('http://127.0.0.1:8128/comments.html')
 nojs.locator('#sessionid').fill('browser-test');nojs.locator('#token').fill('native-form-test-secret')
 nojs.get_by_role('button',name='Kết nối SID',exact=True).click();nojs.wait_for_load_state('networkidle')
 assert 'native-form-test-secret' not in nojs.url and 'token=' not in nojs.url
 assert not errors,errors
 (out/'browser-summary.json').write_text(json.dumps({'result':'passed','mode':'headless Chrome; intercepted API; no media/services','viewport_widths':[320,390,1280],'xss_text_only':True,'same_payload_replay':True,'all_six_controls':True,'native_no_js_token_excluded':True,'page_errors':errors,'physical_phone_tested':False,'audio_heard':False},ensure_ascii=False,indent=2)+'\n')
 browser.close()
print('Browser checks passed at320/390/1280; API mocked; no phone/audio acceptance.')
