'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
class Element {
  constructor(tag = 'div') { this.tagName = tag; this.value = ''; this.disabled = false; this.hidden = false; this.children = []; this.events = {}; this.textContent = ''; }
  addEventListener(name, fn) { this.events[name] = fn; }
  append(...children) { this.children.push(...children); }
  replaceChildren(...children) { this.children = children; }
  setAttribute() {}
  set innerHTML(_) { throw new Error('unsafe HTML sink'); }
  focus() {}
  async fire(name) { return this.events[name]?.({ preventDefault() {} }); }
}
const ids = [...fs.readFileSync('web/comments.html', 'utf8').matchAll(/\bid="([^"]+)"/g)].map(match => match[1]);
const elements = Object.fromEntries(ids.map(id => [id, new Element()]));
const docEvents = {}, winEvents = {}, requests = [], timers = new Map(); let tick = 0;
const document = { hidden: false, getElementById: id => { assert.ok(elements[id], id); return elements[id]; }, createElement: tag => new Element(tag), addEventListener: (n,f) => docEvents[n]=f };
const window = { addEventListener: (n,f) => winEvents[n]=f };
const context = { document, window, AbortController, Date, encodeURIComponent,
 crypto: { getRandomValues: array => { array.fill(++tick); return array; } },
 setTimeout: (fn, ms) => { assert.ok([2000,10000].includes(ms)); const key=++tick; timers.set(key,{fn,ms}); return key; }, clearTimeout: key => timers.delete(key),
 fetch: (url, options) => new Promise((resolve, reject) => requests.push({ url, options, resolve: body => resolve({ ok:true, status:200, json:async()=>body }), fail:reject,
 response: (status, body) => resolve({ok:false,status,json:async()=>body}) })) };
function allText(el) { return [el.textContent, ...el.children.map(allText)].join(' '); }
const flush = async()=> { for(let i=0;i<15;i++) await Promise.resolve(); };
const queue = (extra={}) => ({code:0,data:{ sessionid:'sid-A',intake_paused:false, processing_paused:false,blocked:false,cleanup_error:false,active:null,waiting:[],recent:[],queue_limit:10,...extra }});
const buttons = el => el.children.flatMap(c => c.tagName==='button' ? [c] : buttons(c));
(async()=>{
 assert.ok(fs.existsSync('web/comments.js'), 'operator script must exist');
 vm.runInNewContext(fs.readFileSync('web/comments.js','utf8'), context);
 elements.sessionid.value=''; await elements['connection-form'].fire('submit'); assert.equal(requests.length,0);
 elements.sessionid.value='sid-A'; elements.token.value='secret-test';
 const connecting = elements['connection-form'].fire('submit'); await flush();
 assert.equal(requests[0].url,'/api/comment-queue?sessionid=sid-A');
 assert.equal(requests[0].options.headers.Authorization,'Bearer secret-test');
 requests[0].resolve(queue()); await connecting; await flush(); assert.equal(timers.size,1);
 elements.comment.value='<img src=x onerror=alert(1)>';
 const sending=elements['comment-form'].fire('submit'); await flush();
 const first=requests[1]; const payload=JSON.parse(first.options.body);
 assert.deepEqual(Object.keys(payload).sort(),['comment_id','created_at','live_id','sessionid','source','text']);
 assert.equal(payload.source,'simulated'); assert.equal(payload.sessionid,'sid-A'); assert.match(payload.created_at,/Z$/);
 first.fail(new Error('provider secret-test raw')); await sending; await flush();
 assert.equal(requests.length,2,'network uncertainty must never automatically resend'); assert.equal(elements.replay.disabled,false);
 assert.ok(!allText(elements['send-status']).includes('secret-test'));
 elements.comment.value='edited draft';
 const replaying=elements.replay.fire('click'); await flush(); assert.equal(requests[2].options.body,first.options.body);
 requests[2].resolve({code:0,data:{status:'duplicate',request_id:'req-A',record_status:'waiting'}}); await replaying; await flush();
 // Post-send refresh renders markup as text and targets the exact waiting/active request.
 const snapshotRequest=requests[3]; assert.ok(snapshotRequest.url.startsWith('/api/comment-queue'));
 snapshotRequest.resolve(queue({active:{request_id:'active-1',status:'enqueued',text:'active',source:'tiktok'},waiting:[{request_id:'wait-1',status:'waiting',text:payload.text}],recent:[{request_id:'done-1',status:'completed',answer:'<script>bad</script>',product_ids:['p1']}]})); await flush();
 assert.match(allText(elements.active), /Nguồn: TikTok/);
 assert.match(allText(elements.active), /chuẩn bị phát audio/i);
 assert.match(allText(elements.active), /chưa quan sát âm thanh/);
 assert.ok(allText(elements.waiting).includes(payload.text));
 assert.ok(allText(elements.recent).includes('<script>bad</script>'));
 assert.match(allText(elements.recent),/chưa quan sát âm thanh/);
 const cancel=buttons(elements.waiting)[0].fire('click'); await flush();
 assert.deepEqual(JSON.parse(requests[4].options.body),{sessionid:'sid-A',action:'cancel_waiting',request_id:'wait-1'});
 requests[4].resolve({code:0,data:{status:'cancelled'}}); await cancel; await flush();
 requests[5].resolve(queue({active:{request_id:'active-2',status:'enqueued',text:'current'}})); await flush();
 async function checkControl(element, expected, nextSnapshot) {
   const start=requests.length;
   const operation=element.fire('click'); await flush();
   assert.deepEqual(JSON.parse(requests[start].options.body),expected);
   requests[start].resolve({code:0,data:{status:'ok'}}); await operation; await flush();
   requests[start+1].resolve(nextSnapshot); await flush();
 }
 await checkControl(buttons(elements.active)[0], {sessionid:'sid-A',action:'stop_speaking',request_id:'active-2'}, queue());
 await checkControl(elements['pause-intake'], {sessionid:'sid-A',action:'pause_intake'}, queue({intake_paused:true}));
 await checkControl(elements['pause-intake'], {sessionid:'sid-A',action:'resume_intake'}, queue());
 await checkControl(elements['pause-processing'], {sessionid:'sid-A',action:'pause_processing'}, queue({processing_paused:true}));
 await checkControl(elements['pause-processing'], {sessionid:'sid-A',action:'resume_processing'}, queue());
 // New submissions have a new ID even for identical text.
 elements.comment.value=payload.text;
 const newStart=requests.length;
 const newSubmission=elements['comment-form'].fire('submit'); await flush();
 assert.notEqual(JSON.parse(requests[newStart].options.body).comment_id,payload.comment_id);
 requests[newStart].resolve({code:0,data:{status:'accepted',request_id:'req-B'}}); await newSubmission; await flush();
 requests[newStart+1].resolve(queue()); await flush();
 // A hung POST releases controls at its deadline and never resends automatically.
 const timeoutStart=requests.length;
 const timeoutSend=elements['comment-form'].fire('submit'); await flush();
 const hungPost=requests[timeoutStart];
 const requestDeadline=[...timers.entries()].find(([,timer])=>timer.ms===10000);
 assert.ok(requestDeadline, 'each request needs a bounded deadline');
 timers.delete(requestDeadline[0]); requestDeadline[1].fn(); await timeoutSend; await flush();
 assert.equal(hungPost.options.signal.aborted,true);
 assert.equal(requests.length,timeoutStart+1,'deadline must not automatically resend');
 assert.equal(elements.send.disabled,false); assert.equal(elements.replay.disabled,false);
 assert.match(allText(elements['send-status']), /chưa biết server đã nhận/);
 const timeoutReplay=elements.replay.fire('click'); await flush();
 assert.equal(requests.at(-1).options.body,hungPost.options.body);
 requests.at(-1).resolve({code:0,data:{status:'duplicate',request_id:'req-timeout'}}); await timeoutReplay; await flush();
 requests.at(-1).resolve(queue()); await flush();
 // A poll deadline releases pollGeneration so the next visible tick can recover.
 const pollTick=[...timers.entries()].find(([,timer])=>timer.ms===2000);
 timers.delete(pollTick[0]); pollTick[1].fn(); await flush();
 const hungPoll=requests.at(-1);
 const pollDeadline=[...timers.entries()].find(([,timer])=>timer.ms===10000);
 timers.delete(pollDeadline[0]); pollDeadline[1].fn(); await flush();
 assert.equal(hungPoll.options.signal.aborted,true);
 const recoveredTick=[...timers.entries()].find(([,timer])=>timer.ms===2000);
 assert.ok(recoveredTick,'poll must recover after a deadline');
 const beforeRecovery=requests.length;
 timers.delete(recoveredTick[0]); recoveredTick[1].fn(); await flush();
 assert.equal(requests.length,beforeRecovery+1);
 requests.at(-1).resolve(queue()); await flush();
 assert.equal([...timers.values()].filter(timer=>timer.ms===10000).length,0,'settled requests clear their deadlines');
 // A poll already in flight cannot overlap and cannot contaminate a changed SID.
 const timer=[...timers.values()].find(timer=>timer.ms===2000); timers.clear(); timer.fn(); await flush(); const old=requests.at(-1); const countBeforeHide=requests.length;
 assert.ok(old); docEvents.visibilitychange(); await flush(); assert.equal(requests.length,countBeforeHide,'visible events must not overlap an in-flight poll'); document.hidden=true; docEvents.visibilitychange(); await flush(); assert.equal([...timers.values()].filter(timer=>timer.ms===2000).length,0);
 elements.sessionid.value='sid-B'; elements.sessionid.fire('input');
 old.resolve(queue({active:{request_id:'STALE',status:'enqueued',text:'wrong session'}})); await flush(); assert.ok(!allText(elements.active).includes('STALE'));
 document.hidden=false; docEvents.visibilitychange(); await flush(); assert.equal(requests.length,countBeforeHide);
 const reconnect=elements['connection-form'].fire('submit'); await flush();
 requests.at(-1).response(401,{code:401,msg:'raw secret-test provider error'}); await reconnect; await flush();
 assert.equal(elements.token.value,''); assert.match(allText(elements['connection-status']),/token/i); assert.ok(!allText(elements['connection-status']).includes('secret-test'));
 winEvents.pagehide(); assert.equal(elements.token.value,''); assert.equal(timers.size,0);
 console.log('Operator UI behavior tests passed');
})().catch(error=>{console.error(error);process.exitCode=1;});
