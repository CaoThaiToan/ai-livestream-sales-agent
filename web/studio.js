import {setupPresenters, selectedPresenter, lockPresenter, voiceIssue} from './studio-presenters.js';
import {StudioPeer} from './studio-peer.js';

const $ = id => document.getElementById(id);
const video = $('avatar');
const headers = {'X-KOL-Studio': '1'};
const collectorPath = '/api/studio/collector';
let enabled = false;
let room = null;

function text(node, value) {
  if (node.textContent !== value) node.textContent = value;
}
function note(id, value = '') {
  text($(id), value);
  $(id).hidden = !value;
}
function status(id, label, kind = '') {
  text($(id), label);
  $(id).className = 'signal ' + kind;
}
function icon(id, name) {
  $(id).querySelector('use').setAttribute('href', '#' + name);
}
function clock(seconds, hours = false) {
  const pad = n => String(Math.floor(n)).padStart(2, '0');
  return (hours ? pad(seconds / 3600) + ':' : '') + pad(hours ? seconds / 60 % 60 : seconds / 60) + ':' + pad(seconds % 60);
}
function actionName(id, label, symbol) {
  $(id).title = label;
  $(id).setAttribute('aria-label', label);
  icon(id, symbol);
}
function framing(waist) {
  video.parentElement.classList.toggle('waist', waist);
  $('framing').setAttribute('aria-pressed', String(waist));
  $('framing').title = waist ? 'Xem khung rộng' : 'Xem từ thắt lưng';
  text($('framing'), waist ? '1,25×' : '1×');
}
try { framing(localStorage.getItem('studio.framing.v7') === 'waist'); } catch { /* Storage disabled. */ }
$('framing').onclick = () => {
  const waist = $('framing').getAttribute('aria-pressed') !== 'true';
  framing(waist);
  try { localStorage.setItem('studio.framing.v7', waist ? 'waist' : 'wide'); } catch { /* Session only. */ }
};
function overlay() {
  const visible = $('overlay').getAttribute('aria-pressed') === 'true';
  const item = room?.data?.active;
  $('overlay').title = visible ? 'Ẩn câu hỏi trên video' : 'Hiện câu hỏi trên video';
  $('on-air').hidden = !visible || !item?.text || item.status === 'stopping';
  text($('on-air-text'), item?.text || '');
}
$('overlay').onclick = () => {
  $('overlay').setAttribute('aria-pressed', String($('overlay').getAttribute('aria-pressed') !== 'true'));
  overlay();
};
function volume() {
  actionName('mute', video.muted ? 'Bật tiếng' : 'Tắt tiếng', video.muted ? 'silent' : 'sound');
}
video.addEventListener('volumechange', volume);
$('mute').onclick = async () => {
  video.muted = !video.muted;
  if (!video.muted && video.srcObject) {
    try { await video.play(); }
    catch { if (room) note('issue', 'Chưa bật được âm thanh. Hãy kiểm tra quyền phát tiếng của trình duyệt.'); }
  }
};
$('fullscreen').onclick = async () => {
  try {
    if (document.fullscreenElement) await document.exitFullscreen();
    else if ($('stage').requestFullscreen) await $('stage').requestFullscreen();
    else video.webkitEnterFullscreen();
  } catch { note('issue', 'Trình duyệt chưa cho phép xem toàn màn hình.'); }
};
document.addEventListener('fullscreenchange', () => {
  const full = !!document.fullscreenElement;
  actionName('fullscreen', full ? 'Thoát toàn màn hình' : 'Toàn màn hình', full ? 'shrink' : 'expand');
});

class RequestError extends Error {
  constructor(status, reason) {
    super('Yêu cầu chưa thành công');
    this.status = status;
    this.reason = reason;
  }
}
async function api(path, payload, owner) {
  const abort = new AbortController();
  const cancel = () => abort.abort();
  owner?.signal.addEventListener('abort', cancel, {once: true});
  const deadline = setTimeout(cancel, path === collectorPath ? 15000 : 8000);
  try {
    const response = await fetch(path, {
      method: payload ? 'POST' : 'GET', cache: 'no-store', signal: abort.signal,
      headers: payload ? {...headers, 'Content-Type': 'application/json'} : headers,
      body: payload ? JSON.stringify(payload) : undefined,
    });
    const result = await response.json();
    if (!response.ok || result.code !== 0) {
      throw new RequestError(response.status, result.data?.status || result.msg);
    }
    return result.data;
  } finally {
    clearTimeout(deadline);
    owner?.signal.removeEventListener('abort', cancel);
  }
}
function message(error) {
  if (error.reason === 'invalid_target') return 'Nhập @tài_khoản hoặc link dạng https://www.tiktok.com/@tài_khoản/live.';
  if (error.reason === 'collector_busy') return 'Phiên này đã có kết nối TikTok. Hãy ngắt kết nối hiện tại trước.';
  if (error.reason === 'collector_unavailable') return 'Chưa mở được kết nối TikTok. Kiểm tra bộ thu trên máy chủ.';
  if (error.status === 429) return 'Hàng chờ đã đầy. Hãy đợi một lượt hoàn tất rồi gửi lại.';
  if (error.reason === 'paused') return 'Hàng chờ đang tạm ngừng nhận. Bấm Tiếp tục nhận rồi gửi lại.';
  if ([404, 409].includes(error.status)) return 'Trạng thái đã thay đổi. Kiểm tra hàng chờ rồi thử lại.';
  if ([401, 403].includes(error.status)) return 'Mở trang Studio từ liên kết trên máy chạy avatar.';
  return 'Chưa xác nhận được kết quả. Kiểm tra kết nối rồi thử lại.';
}

const labels = {
  waiting: 'Đang chờ', processing: 'Đang xử lý', enqueued: 'Đang phát', completed: 'Đã phát xong',
  cancelled: 'Đã hủy', failed: 'Xử lý thất bại', error: 'Xử lý thất bại', stopping: 'Đang dừng',
  grouped: 'Đã gộp', filtered: 'Đã lọc', spam: 'Thư rác', off_topic: 'Ngoài chủ đề',
};
function recordStatus(item, isPlaying) {
  if (item.status === 'enqueued' && !isPlaying) return 'Đang chuẩn bị giọng';
  if (item.status === 'failed') {
    if (item.agent_status === 'error') return 'Không tạo được câu trả lời';
    if (item.error === 'audio end timeout') return 'Quá hạn phát âm thanh';
    if (item.error === 'audio cleanup failed') return 'Không dừng được âm thanh';
    if (item.error === 'avatar session closed') return 'Phiên đã đóng';
    if (item.error === 'speech processing failed' && item.answer) return 'Không phát được giọng';
  }
  return labels[item.status];
}
function element(tag, content, className = '') {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = content;
  return node;
}
function renderRecord(row, item, action) {
  // Keep the question, answer and action nodes stable while counters and states change.
  if (!row.children.length) {
    row.append(element('div', '', 'meta'), element('p', ''), element('div', '', 'answer'));
    if (action) {
      const control = element('button', action === 'cancel_waiting' ? 'Hủy lượt' : 'Dừng nói');
      control.dataset.action = action;
      control.onclick = () => command(action, item.request_id);
      row.append(control);
    }
  }
  const [meta, question, answer, button] = row.children;
  const isPlaying = item.status === 'enqueued' && room?.data?.active?.request_id === item.request_id &&
    room.data.gesture && room.data.gesture !== 'idle';
  const details = [recordStatus(item, isPlaying), labels[item.skip_reason],
    item.voice_issue && voiceIssue(item.voice_issue),
    item.voice_backup === 'local' ? 'Giọng máy ngoại tuyến' : item.voice_backup === 'edge' && 'Dự phòng Edge',
    item.priority === 2 ? 'Đặt hàng' : item.priority === 1 ? 'Giá, tồn kho' : '',
    item.group_size > 1 ? 'Gộp ' + item.group_size + ' câu' : '', ...(item.product_ids || [])].filter(Boolean).join(' · ');
  const source = item.source === 'tiktok' ? 'TikTok' : item.source === 'simulated' ? 'Mô phỏng' : 'Nguồn khác';
  if (!meta.childElementCount) {
    meta.append(element('span', source, source === 'TikTok' ? 'badge tiktok' : 'badge'), element('span', ''));
  }
  row.classList.toggle('current', room?.data?.active?.request_id === item.request_id);
  text(meta.lastChild, details);
  meta.lastChild.className = item.status === 'completed' ? 'done' : item.status === 'failed' ? 'failed' : '';
  text(question, item.text || '');
  answer.hidden = !item.answer;
  if (item.answer && !answer.childElementCount) answer.append(element('b', 'KOL AI'), element('span', ''));
  if (item.answer) text(answer.lastChild, item.answer);
  if (button) button.disabled = !!room?.controlling || item.status === 'stopping';
}
function renderList(id, records, action) {
  const root = $(id);
  const kept = new Map([...root.children].map(row => [row.dataset.id, row]));
  const ids = new Set(records.map(item => item.request_id));
  for (const [key, row] of kept) if (!ids.has(key)) row.remove();
  records.forEach((item, index) => {
    const row = kept.get(item.request_id) || element('article', '');
    row.dataset.id = item.request_id;
    renderRecord(row, item, action);
    if (root.children[index] !== row) root.insertBefore(row, root.children[index] || null);
  });
}
let followingChat = true;
function bottom() {
  followingChat = true;
  $('thread').scrollTop = $('thread').scrollHeight;
  $('latest').hidden = true;
}
function nearBottom() {
  const thread = $('thread');
  return thread.scrollHeight - thread.scrollTop - thread.clientHeight < 40;
}
$('thread').onscroll = () => {
  followingChat = nearBottom();
  if (followingChat) $('latest').hidden = true;
};
new ResizeObserver(() => {
  if (followingChat && !window.getSelection()?.toString()) bottom();
}).observe($('thread'));
$('latest').onclick = bottom;
function renderChat(records) {
  const thread = $('thread');
  const follow = (thread.hidden || nearBottom()) && !window.getSelection()?.toString();
  const newest = thread.lastElementChild?.dataset.id;
  renderList('thread', records);
  $('empty').hidden = !!records.length;
  thread.hidden = !records.length;
  $('suggestions').hidden = !!records.length;
  if (follow || !records.length) bottom();
  else if (newest !== thread.lastElementChild?.dataset.id) $('latest').hidden = false;
}
const tabs = [...document.querySelectorAll('[role=tab]')];
const wide = matchMedia('(min-width: 1160px)');
function selectTab(tab) {
  if (wide.matches && tab === $('tab-chat')) tab = $('tab-queue');
  $('tab-chat').hidden = wide.matches;
  $('chat-view').setAttribute('role', wide.matches ? 'region' : 'tabpanel');
  $('chat-view').setAttribute('aria-labelledby', wide.matches ? 'chat-heading' : 'tab-chat');
  for (const button of tabs) {
    const selected = button === tab;
    button.setAttribute('aria-selected', String(selected));
    button.tabIndex = selected ? 0 : -1;
    $(button.getAttribute('aria-controls')).hidden = !selected && !button.hidden;
  }
  if (tab === $('tab-chat')) bottom();
}
wide.addEventListener('change', () => {
  selectTab(wide.matches ? $('tab-queue') : $('tab-chat'));
  bottom();
});
selectTab($('tab-chat'));
for (const tab of tabs) {
  tab.onclick = () => selectTab(tab);
  tab.onkeydown = event => {
    const visible = tabs.filter(button => !button.hidden);
    const index = visible.indexOf(tab);
    const next = {ArrowLeft: index - 1, ArrowRight: index + 1, Home: 0, End: visible.length - 1}[event.key];
    if (next === undefined) return;
    event.preventDefault();
    const target = visible[(next + visible.length) % visible.length];
    target.focus();
    selectTab(target);
  };
}

function stats(id, readings, names) {
  const list = $(id);
  for (const [key, name] of Object.entries(names)) {
    const value = readings?.[key];
    let row = list.querySelector('[data-key="' + key + '"]');
    if (!row) {
      row = element('div', '');
      row.dataset.key = key;
      row.append(element('dt', name), element('dd', ''));
      list.append(row);
    }
    text(row.lastChild, Number.isSafeInteger(value) ? String(value) : '—');
  }
}
function renderQueue(data) {
  const waiting = data?.waiting || [];
  const count = waiting.length;
  note('count', count ? String(count) : '');
  $('totals').hidden = !data;
  text($('received'), String(data?.stats?.received ?? 0));
  text($('completed'), String(data?.stats?.completed ?? 0));
  text($('pending'), String(count));
  text($('active-heading'), data?.active?.status === 'enqueued' && data.gesture && data.gesture !== 'idle'
    ? 'Đang trả lời' : data?.active ? 'Đang xử lý' : 'Lượt hiện tại');
  const paused = data?.intake_paused;
  const blocked = data?.blocked || data?.cleanup_error;
  text($('pause-intake'), paused ? 'Tiếp tục nhận' : 'Tạm ngừng nhận');
  text($('pause-processing'), data?.processing_paused ? 'Tiếp tục xử lý' : 'Tạm ngừng xử lý');
  $('pause-intake').disabled = $('pause-processing').disabled = !data || !!room?.controlling;
  text($('queue-status'), !data ? 'Bắt đầu phiên để quản lý hàng chờ.' : blocked ? 'Đang dọn âm thanh của lượt trước.' :
    (paused ? 'Đã ngừng nhận' : count >= data.queue_limit ? 'Đã đầy' : 'Đang nhận') +
    (data.processing_paused ? ' · Tạm dừng sau lượt hiện tại' : ' · Ưu tiên đặt hàng, giá và tồn kho'));
  renderList('active', data?.active ? [data.active] : [], 'stop_speaking');
  renderList('waiting', waiting, 'cancel_waiting');
  text($('occupancy'), data ? 'Đang chờ ' + count + '/' + data.queue_limit : 'Đang chờ');
  if (!data?.active) $('active').append(element('p', 'Chưa có lượt đang xử lý.', 'empty-line'));
  if (!count) $('waiting').append(element('p', 'Hàng chờ trống.', 'empty-line'));
}
const gestures = {
  identity: 'Đang giới thiệu bản thân', catalog: 'Đang giới thiệu các mẫu',
  consult: 'Đang tư vấn', compare: 'Đang so sánh sản phẩm',
  shipping: 'Đang tư vấn giao hàng', warranty: 'Đang giải thích chính sách',
  order: 'Đang hướng dẫn đặt hàng',
  idle: 'Đang lắng nghe', greet: 'Đang chào khách', price: 'Đang báo giá', stock: 'Đang báo tồn kho',
  thanks: 'Đang cảm ơn khách', apology: 'Đang xin lỗi khách',
  product: 'Đang giới thiệu sản phẩm', clarify: 'Đang hỏi thêm thông tin',
};
const reasons = {
  not_live: 'Kênh chưa LIVE', target_not_found: 'Không tìm thấy kênh', version_mismatch: 'Cần cập nhật bộ thu',
  evidence_cap: 'Đã đầy nhật ký', identity_registry_full: 'Đã đạt giới hạn mã bình luận',
  duration: 'Đã hết giờ', operator_stop: 'Đã ngắt kết nối', provider_ended: 'LIVE đã kết thúc',
  provider_error: 'Không vào được LIVE', disconnected: 'Mất kết nối', room_changed: 'LIVE đã thay đổi',
};
function running(studio) {
  return ['starting', 'running', 'stopping'].includes(studio?.state);
}
function sourceStatus() {
  const studio = room?.data?.studio;
  const feed = room?.data?.collector;
  const ending = studio?.state === 'stopping' || room?.pending === 'stop';
  const starting = room?.pending === 'start' || studio?.state === 'starting';
  const online = !starting && !ending && ['connected', 'backpressure'].includes(feed?.state);
  const active = running(studio) || online;
  const reason = studio?.reason || feed?.stop_reason;
  const stopped = !active && (studio || feed?.state === 'stopped');
  const manual = online && !running(studio);
  const frozen = !!room?.pending || ending || (!!room && !room.sid);
  text($('live-elapsed'), clock(starting ? 0 : feed?.elapsed_seconds ?? 0, true));
  $('target').disabled = active || frozen || !enabled;
  $('connect').disabled = frozen || !enabled || manual;
  text($('connect').querySelector('span'), active ? 'Ngắt kết nối' : stopped ? 'Kết nối lại' : 'Kết nối');
  icon('connect', active ? 'stop' : 'link');
  let label = 'Chưa kết nối', hint = '', kind = '';
  if (ending) label = 'Đang ngắt kết nối…';
  else if (starting) label = 'Đang kết nối…';
  else if (online) {
    const full = feed.state === 'backpressure';
    label = full ? 'Hàng chờ đầy' : 'Đã kết nối';
    kind = full ? 'warn' : 'online';
    hint = 'Đã thu ' + feed.received + ' bình luận' +
      (full ? ' · Tự gửi lại khi có chỗ.' : manual ? ' · Kết nối từ bên ngoài Studio.' : '');
  } else if (feed?.state === 'stale' && !stopped) {
    label = 'Mất tín hiệu cập nhật';
    kind = 'warn';
  } else if (active) label = 'Đang chờ TikTok…';
  else if (stopped) {
    label = reasons[reason] || 'Đã dừng thu';
    kind = reason === 'operator_stop' ? '' : 'warn';
    hint = ['duration', 'evidence_cap', 'identity_registry_full'].includes(reason) ? 'Bấm Kết nối lại để thu tiếp trong cùng phiên.' :
      reason === 'not_live' ? 'Chờ kênh bắt đầu LIVE rồi kết nối lại.' :
      reason === 'target_not_found' ? 'Kiểm tra lại tên tài khoản hoặc liên kết LIVE.' :
      reason === 'version_mismatch' ? 'Kiểm tra phiên bản TikTokLive trong môi trường bộ thu.' :
      reason === 'provider_error' ? 'Chưa kết nối được với TikTok. Bạn có thể thử lại hoặc tiếp tục dùng bình luận mô phỏng.' :
      reason === 'operator_stop' ? '' : 'Kiểm tra tên kênh và chắc chắn kênh đang LIVE, rồi kết nối lại.';
  }
  status('source-status', label, kind);
  text($('chat-signal'), online ? 'TikTok LIVE' : room?.sid ? 'Phiên thử' : '');
  if (room?.sid && !room.disconnected) {
    status('stage-status', online ? 'Đang nhận LIVE' : 'Trong Studio', 'online');
  }
  note('source-hint', hint);
  text($('empty-title'), !enabled ? 'Chưa mở Studio' : online ? 'Đang chờ bình luận' :
    room?.sid ? 'KOL AI đã sẵn sàng' : room ? 'Đang mở phiên…' : 'Phòng đã sẵn sàng');
  text($('empty-copy'), !enabled ? 'Mở Studio trên máy chạy avatar để bắt đầu.' : online ?
    'Bình luận TikTok và câu trả lời của KOL AI sẽ xuất hiện ở đây.' :
    room ? 'Kết nối với TikTok LIVE hoặc gửi một câu hỏi mô phỏng bên dưới.' :
    'Nhập kênh TikTok đang LIVE rồi chọn Kết nối, hoặc bắt đầu phiên để thử giọng KOL AI.');
}
function update(data) {
  if (room) room.data = data;
  overlay();
  const recent = data?.recent || [];
  renderChat(recent);
  renderQueue(data);
  stats('tiktok-stats', data?.collector, {received: 'Đã thu', buffered: 'Chờ gửi', not_sent: 'Không gửi', unknown_delivery: 'Chưa rõ kết quả'});
  stats('room-stats', data?.stats, {received: 'Đã nhận', accepted: 'Vào hàng chờ', completed: 'Phát xong', grouped: 'Đã gộp',
    filtered: 'Đã lọc', failed: 'Lỗi', cancelled: 'Đã hủy', spam: 'Thư rác', off_topic: 'Ngoài chủ đề'});
  const product = data?.gesture !== 'idle' && data?.active?.product_ids?.join(', ');
  const caption = gestures[data?.gesture] || (data?.active ? 'Đang trả lời' : gestures.idle);
  text($('gesture'), !room ? 'Chờ bắt đầu phiên' : !room.sid ? 'Đang mở phiên…' : caption + (product ? ' · ' + product : ''));
  sourceStatus();
  buttons();
}
function buttons() {
  lockPresenter(!!room);
  $('session').disabled = !enabled;
  text($('session').querySelector('span'), room?.sid ? 'Kết thúc phiên' : room ? 'Hủy kết nối' : 'Bắt đầu phiên');
  icon('session', room ? 'stop' : 'play');
  $('send').disabled = !room?.sid || !!room.sending || !$('comment').value.trim();
}

async function watchQueue(owner) {
  // Use fetch so the stream has the same Studio header as other requests.
  const controller = new AbortController();
  const abort = () => controller.abort();
  const resetTimeout = () => {
    clearTimeout(owner.watchdog);
    owner.watchdog = setTimeout(abort, 10000);
  };
  owner.signal.addEventListener('abort', abort, {once: true});
  owner.streaming = true;
  resetTimeout();
  try {
    const url = '/api/comment-queue?stream=1&sessionid=' + encodeURIComponent(owner.sid);
    const response = await fetch(url, {headers, signal: controller.signal, cache: 'no-store'});
    if (!response.ok || !response.headers.get('content-type')?.startsWith('application/x-ndjson')) return;
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let pending = '';
    while (room === owner) {
      const {value, done} = await reader.read();
      if (done || room !== owner) return;
      resetTimeout();
      const lines = (pending + value).split('\n');
      pending = lines.pop();
      for (const line of lines) {
        if (line) update(JSON.parse(line));
      }
      note('poll-status');
    }
  } catch {
    // Older browsers and interrupted streams use the snapshot endpoint.
  } finally {
    clearTimeout(owner.watchdog);
    owner.signal.removeEventListener('abort', abort);
    controller.abort();
    owner.streaming = false;
    if (room === owner) poll(owner);
  }
}

async function poll(owner) {
  if (room !== owner || !owner.sid || owner.streaming) return;
  clearTimeout(owner.timer);
  if (owner.polling) { owner.again = true; return; }
  owner.polling = true;
  try {
    const data = await api('/api/comment-queue?sessionid=' + encodeURIComponent(owner.sid), null, owner);
    if (room !== owner || owner.again) return;
    update(data);
    note('poll-status');
  } catch (error) {
    if (room !== owner) return;
    if ([401, 403, 404].includes(error.status)) {
      closeRoom('Phiên không còn hoạt động. Hãy bắt đầu phiên mới.');
    } else note('poll-status', 'Mất kết nối hàng chờ. Đang tự thử lại…');
  } finally {
    owner.polling = false;
    if (room === owner) owner.timer = setTimeout(() => poll(owner), owner.again ? 0 : 1000);
    owner.again = false;
  }
}
async function command(action, requestId) {
  const owner = room;
  if (!owner?.data || owner.controlling) return;
  owner.controlling = true;
  note('issue');
  renderQueue(owner.data);
  try {
    await api('/api/comment-controls', {sessionid: owner.sid, action, request_id: requestId}, owner);
  } catch (error) {
    if (room === owner) note('issue', message(error));
  } finally {
    if (room === owner) {
      owner.controlling = false;
      renderQueue(owner.data);
      poll(owner);
    }
  }
}
$('pause-intake').onclick = () => command(room?.data?.intake_paused ? 'resume_intake' : 'pause_intake');
$('pause-processing').onclick = () => command(room?.data?.processing_paused ? 'resume_processing' : 'pause_processing');
$('comment').oninput = () => { note('receipt'); buttons(); };
for (const button of $('suggestions').children) {
  button.onclick = () => {
    $('comment').value = button.textContent;
    $('comment').focus();
    note('receipt', room?.sid ? '' : 'Bấm Bắt đầu phiên để gửi câu hỏi thử.');
    buttons();
  };
}
$('composer').onsubmit = async event => {
  event.preventDefault();
  const owner = room;
  const question = $('comment').value.trim();
  if (!owner?.sid || !question || owner.sending) return;
  owner.sending = true;
  // Retry an unacknowledged question with the same ID to avoid double speech.
  if (owner.retry?.text !== question) {
    owner.retry = {sessionid: owner.sid, source: 'simulated', live_id: 'studio',
      comment_id: crypto.randomUUID(), text: question, created_at: new Date().toISOString()};
  }
  buttons();
  note('receipt', 'Đang gửi…');
  try {
    const result = await api('/api/comments', owner.retry, owner);
    if (room !== owner) return;
    owner.retry = null;
    if ($('comment').value.trim() === question) $('comment').value = '';
    note('receipt', result.status === 'duplicate' ? 'Đã nhận câu này trước đó.' : '');
    poll(owner);
  } catch (error) {
    if (room === owner) note('receipt', message(error));
  } finally {
    if (room === owner) { owner.sending = false; buttons(); }
  }
};

async function collector(action) {
  const owner = room;
  if (!owner?.sid || owner.pending) return;
  const payload = {sessionid: owner.sid, action};
  if (action === 'start') {
    payload.target = $('target').value.trim();
  }
  const previous = owner.data;
  owner.pending = action;
  note('issue');
  sourceStatus();
  try {
    const result = await api(collectorPath, payload, owner);
    if (room !== owner) return;
    if (action === 'start' && result?.target) $('target').value = result.target;
    // A stream update can arrive before the launcher response.
    if (owner.data === previous) {
      owner.data = {...owner.data, studio: result, collector: action === 'start' ? null : previous?.collector};
    }
  } catch (error) {
    if (room === owner) note('issue', message(error));
  } finally {
    if (room === owner) {
      owner.pending = null;
      sourceStatus();
      poll(owner);
    }
  }
}
function closeRoom(reason = '') {
  const owner = room;
  room = null;
  if (owner) {
    clearTimeout(owner.timer);
    clearInterval(owner.clock);
    owner.controller.abort();
    if (owner.sid && (owner.pending === 'start' || running(owner.data?.studio))) {
      fetch(collectorPath, {method: 'POST', headers: {...headers, 'Content-Type': 'application/json'},
        body: JSON.stringify({sessionid: owner.sid, action: 'stop'}), keepalive: true}).catch(() => {});
    }
    owner.peer.close();
  }
  note('receipt');
  note('issue', reason);
  note('poll-status');
  text($('elapsed'), '00:00:00');
  status('room-status', 'Chưa bắt đầu');
  status('stage-status', 'Xem trước');
  selectTab($('tab-chat'));
  update(null);
}
function onPeer(owner, state) {
  if (room !== owner) return;
  if (state === 'failed' || state === 'closed') {
    closeRoom('Đã mất kết nối avatar. Hãy bắt đầu lại phiên.');
  } else if (state === 'disconnected') {
    owner.disconnected = true;
    status('stage-status', 'Mất tín hiệu', 'warn');
    status('room-status', 'Mất kết nối avatar', 'warn');
  } else if (state === 'connected') {
    owner.disconnected = false;
    sourceStatus();
    status('room-status', 'Phiên đang mở', 'online');
  }
}
async function openRoom() {
  if (room || !enabled) return;
  const autoConnect = !!$('target').value.trim();
  if (autoConnect && !$('source-form').reportValidity()) return;
  const controller = new AbortController();
  const owner = {controller, signal: controller.signal};
  owner.peer = new StudioPeer(video, state => onPeer(owner, state));
  room = owner;
  note('issue');
  note('receipt');
  status('room-status', 'Đang mở phiên…');
  status('stage-status', 'Đang kết nối…');
  update(null);
  try {
    const sid = await owner.peer.start(selectedPresenter());
    if (room !== owner) return;
    owner.sid = sid;
    const start = performance.now();
    owner.clock = setInterval(() => {
      text($('elapsed'), clock((performance.now() - start) / 1000, true));
    }, 1000);
    update(null);
    watchQueue(owner);
    if (autoConnect) collector('start');
  } catch (error) {
    if (room === owner) closeRoom(error.message);
  }
}
$('session').onclick = () => room ? closeRoom() : openRoom();
$('source-form').onsubmit = event => {
  event.preventDefault();
  if (running(room?.data?.studio)) return collector('stop');
  if (!$('target').value.trim()) {
    note('issue', 'Nhập @tài_khoản hoặc liên kết TikTok LIVE.');
    $('target').focus();
    return;
  }
  if (!room) openRoom();
  else collector('start');
};
window.addEventListener('pagehide', () => closeRoom());
document.addEventListener('visibilitychange', () => {
  if (!document.hidden && room?.sid) poll(room);
});

async function init() {
  try {
    enabled = (await api('/api/studio/config')).enabled === true;
  } catch (error) { note('issue', message(error)); }
  $('instructions').hidden = enabled;
  if (enabled) {
    try {
      await setupPresenters(api, headers);
    } catch {
      note('issue', 'Không tải được danh sách MC. Bạn vẫn có thể mở phiên mặc định.');
    }
  }
  update(null);
}
init();
