'use strict';
(() => {
  const $ = id => document.getElementById(id);
  const labels = {
    waiting: 'Đang chờ', processing: 'Đang xử lý', enqueued: 'Đang chuẩn bị phát audio · chưa quan sát âm thanh',
    completed: 'Server đã kết thúc audio · chưa quan sát âm thanh',
    cancelled: 'Đã hủy', error: 'Xử lý lỗi', failed: 'Xử lý lỗi', stopping: 'Đang dừng và dọn âm thanh',
    grouped: 'Đã gộp', filtered: 'Đã lọc'
  };
  const collectorStates = {
    connected: 'Đã kết nối', backpressure: 'Hàng đợi đầy',
    stale: 'Mất tín hiệu cập nhật', stopped: 'Đã dừng'
  };
  // getRandomValues also works on the trusted HTTP LAN used by the phone.
  const uniqueId = () => Array.from(crypto.getRandomValues(new Uint32Array(4)),
    value => value.toString(16).padStart(8, '0')).join('');
  let session = null;
  let generation = 0;
  let timer = null;
  let pollGeneration = null;
  let busy = false;
  let lastPayload = null;
  let snapshot = null;
  const controllers = new Set();
  const text = (id, value) => { $(id).textContent = value; };
  const current = epoch => session !== null && epoch === generation;
  const clearTimer = () => { if (timer !== null) clearTimeout(timer); timer = null; };
  function updateButtons() {
    $('send').disabled = !session || busy;
    $('replay').disabled = !session || busy || !lastPayload;
    $('pause-intake').disabled = !session || busy || !snapshot;
    $('pause-processing').disabled = !session || busy || !snapshot;
    $('disconnect').disabled = !session;
  }
  function renderDashboard(stats, collector) {
    // Session totals and per-run counts have different lifetimes. Missing values aren't zero.
    function count(id, value) {
      text(id, Number.isSafeInteger(value) && value >= 0 ? String(value) : '—');
    }
    for (const key of ['received', 'accepted', 'completed', 'filtered', 'grouped', 'failed', 'cancelled', 'spam', 'off_topic']) {
      count('stats-' + key, stats?.[key]);
    }
    count('collector-received', collector?.received);
    count('collector-not-sent', collector?.not_sent);
    count('collector-buffered', collector?.buffered);
    count('collector-unknown', collector?.unknown_delivery);
    const state = collector?.state;
    const expired = state === 'stopped' && collector.stop_reason === 'duration';
    const running = state === 'connected' || state === 'backpressure';
    const seconds = collector?.remaining_seconds;
    const pad = value => String(Math.floor(value)).padStart(2, '0');
    text('collector-clock', running && Number.isFinite(seconds) && seconds >= 0
      ? pad(seconds / 60) + ':' + pad(seconds % 60) : '—');
    text('collector-state', expired ? 'Đã hết giờ' : collectorStates[state] || 'Chưa có tín hiệu');
    $('collector-state').className = state === 'connected' ? 'online' : state ? 'warning' : '';
    const hints = {
      connected: 'Số liệu của lần thu gần nhất.',
      backpressure: 'Bộ thu tự thử lại khi hàng đợi có chỗ. Bình luận quá hạn sẽ bị bỏ qua.',
      stopped: expired ? 'Chạy lại bộ thu TikTok để tiếp tục.' : 'Kiểm tra lý do dừng ở terminal chạy bộ thu TikTok.',
      stale: 'Số liệu từ lần cập nhật cuối. Kiểm tra bộ thu TikTok.'
    };
    text('collector-hint', hints[state] || 'Kiểm tra bộ thu TikTok của phiên này.');
  }
  function clearQueue() {
    snapshot = null;
    for (const id of ['active', 'waiting', 'recent']) $(id).replaceChildren();
    $('dashboard').hidden = true;
    renderDashboard(null, null);
    $('occupancy').hidden = true;
    text('pause-intake', 'Tạm ngừng nhận');
    text('pause-processing', 'Tạm ngừng xử lý');
    updateButtons();
  }
  function disconnect(clearToken = false) {
    generation += 1;
    session = null;
    $('connection-settings').open = true;
    lastPayload = null;
    busy = false;
    clearTimer();
    for (const controller of controllers) controller.abort();
    controllers.clear();
    if (clearToken) $('token').value = '';
    clearQueue();
    text('queue-status', 'Kết nối SID để xem hàng đợi.');
    text('send-status', '');
    text('connection-status', 'Chưa kết nối. Nhập SID đang hoạt động và token nếu server yêu cầu.');
  }
  function failureMessage(status, data) {
    if (status === 401 || status === 403) return 'Không có quyền truy cập. Nhập lại token đúng với COMMENT_API_TOKEN trên server rồi kết nối lại. LAN cần server cấu hình token.';
    if (status === 404) return 'Không tìm thấy SID hoặc lượt này. Kiểm tra SID đang hoạt động rồi kết nối lại.';
    if (status === 429) return 'Hàng chờ đã đầy. Chờ bớt mục hoặc hủy một mục chờ rồi thử lại bằng nút gửi lại.';
    if (status === 409 && data?.status === 'paused') return 'Đang tạm ngừng nhận. Tiếp tục nhận rồi gửi lại cùng bình luận nếu cần.';
    if (status === 409) return 'Trạng thái đã thay đổi hoặc avatar đang bận. Kiểm tra hàng đợi trước khi thao tác lại.';
    if (status === 400 || status === 413) return 'Dữ liệu không hợp lệ. Kiểm tra SID và bình luận tối đa 500 ký tự.';
    return 'Server chưa sẵn sàng. Kiểm tra kết nối và trạng thái server rồi thử lại.';
  }
  async function api(path, payload, epoch) {
    const controller = new AbortController();
    controllers.add(controller);
    const headers = { Accept: 'application/json' };
    if (session.token) headers.Authorization = `Bearer ${session.token}`;
    if (payload) headers['Content-Type'] = 'application/json';
    let deadline;
    try {
      // Bound both the HTTP response and its body, including stalled connections.
      const aborted = new Promise((resolve, reject) => {
        controller.signal.addEventListener('abort', () => reject(new Error('request_aborted')), { once: true });
        deadline = setTimeout(() => controller.abort(), 10000);
      });
      const request = async () => {
        const response = await fetch(path, {
          method: payload ? 'POST' : 'GET', headers, cache: 'no-store',
          credentials: 'omit', referrerPolicy: 'no-referrer', signal: controller.signal,
          ...(payload ? {body: JSON.stringify(payload)} : {})
        });
        return { response, body: await response.json() };
      };
      const { response, body } = await Promise.race([request(), aborted]);
      if (!current(epoch)) return null;
      if (!response.ok || body.code !== 0) {
        const message = failureMessage(response.status, body.data);
        if (response.status === 401 || response.status === 403) {
          disconnect(true);
          text('connection-status', message);
          return null;
        }
        throw { publicMessage: message };
      }
      return body.data;
    } finally { clearTimeout(deadline); controllers.delete(controller); }
  }
  function paragraph(parent, value, className = '') {
    const node = document.createElement('p');
    node.textContent = value;
    node.className = className;
    parent.append(node);
  }
  function record(item, action) {
    const node = document.createElement('article');
    node.className = 'record';
    const filter = { spam: 'thư rác', off_topic: 'ngoài chủ đề' }[item.skip_reason];
    const status = labels[item.status] || 'Trạng thái chưa xác định';
    paragraph(node, filter ? status + ' · ' + filter : status, 'record-status');
    if (item.priority === 2) paragraph(node, 'Ưu tiên đặt hàng', 'priority order');
    if (item.priority === 1) paragraph(node, 'Giá hoặc tồn kho', 'priority');
    if (item.group_size > 1) paragraph(node, 'Trả lời chung cho ' + item.group_size + ' bình luận', 'group');
    if (item.grouped_into) paragraph(node, 'Gộp vào lượt ' + item.grouped_into, 'group');
    paragraph(node, item.text || 'Không có nội dung bình luận.', 'comment');
    paragraph(node, `Lượt: ${item.request_id || '—'}`, 'identifier');
    if (item.source) paragraph(node, `Nguồn: ${item.source === 'tiktok' ? 'TikTok' : item.source === 'simulated' ? 'simulated' : item.source}`, 'identifier');
    if (item.comment_id) paragraph(node, `Bình luận: ${item.comment_id}`, 'identifier');
    if (typeof item.answer === 'string') paragraph(node, `Trả lời: ${item.answer || 'Chưa có câu trả lời.'}`);
    if (Array.isArray(item.product_ids)) paragraph(node, `Sản phẩm: ${item.product_ids.join(', ') || 'Không có'}`);
    if (item.agent_status) paragraph(node, `Kết quả tư vấn: ${item.agent_status}`);
    if (item.error) paragraph(node, 'Lượt gặp lỗi xử lý. Kiểm tra trạng thái server trước khi thử lại.');
    if (action && item.request_id) {
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = action === 'cancel_waiting' ? 'Hủy mục chờ này' : 'Dừng lượt đang nói này';
      button.className = 'danger';
      const epoch = generation;
      button.addEventListener('click', () => {
        if (current(epoch)) return control(action, item.request_id);
      });
      node.append(button);
    }
    return node;
  }
  function render(data) {
    const previous = snapshot;
    snapshot = data;
    renderDashboard(data.stats, data.collector);
    $('dashboard').hidden = false;
    $('occupancy').hidden = !data.queue_limit;
    $('occupancy').max = data.queue_limit;
    $('occupancy').value = data.waiting.length;
    const full = data.waiting.length >= data.queue_limit;
    $('occupancy').className = full ? 'full' : '';
    const intake = data.intake_paused ? 'Tạm ngừng nhận' : full ? 'Hàng đợi đầy' : 'Đang nhận';
    const processing = data.processing_paused ? 'Tạm ngừng xử lý' : data.active ? 'Đang xử lý' : 'Sẵn sàng';
    const blocked = data.blocked || data.cleanup_error;
    text('queue-status', (blocked ? 'Đang dọn âm thanh' : intake + ' · ' + processing) +
      ' · Chờ ' + data.waiting.length + '/' + data.queue_limit +
      (data.cleanup_error ? '. Kiểm tra lỗi âm thanh trên máy chủ.' : ''));
    text('pause-intake', data.intake_paused ? 'Tiếp tục nhận' : 'Tạm ngừng nhận');
    text('pause-processing', data.processing_paused ? 'Tiếp tục xử lý' : 'Tạm ngừng xử lý');
    // A collector heartbeat must not replace focused controls or interrupt text selection.
    const changed = id => !previous || JSON.stringify(previous[id]) !== JSON.stringify(data[id]);
    if (changed('active')) {
      $('active').replaceChildren();
      if (data.active) $('active').append(record(data.active, 'stop_speaking'));
      else paragraph($('active'), 'Chưa có lượt đang chạy.');
    }
    for (const [id, records, action] of [['waiting', data.waiting, 'cancel_waiting'], ['recent', data.recent, null]]) {
      if (!changed(id)) continue;
      $(id).replaceChildren(...records.map(item => record(item, action)));
      if (!records.length) paragraph($(id), id === 'waiting' ? 'Không có bình luận đang chờ.' : 'Chưa có lượt gần đây.');
    }
    updateButtons();
  }
  function schedule(epoch) {
    clearTimer();
    if (current(epoch) && !document.hidden) timer = setTimeout(() => { timer = null; refresh(epoch); }, 2000);
  }
  async function refresh(epoch = generation) {
    if (!current(epoch) || document.hidden || pollGeneration === epoch) return;
    clearTimer();
    pollGeneration = epoch;
    try {
      const data = await api(`/api/comment-queue?sessionid=${encodeURIComponent(session.sid)}`, null, epoch);
      if (!current(epoch)) return;
      if (!data) throw new Error('missing_queue');
      render(data);
      if (!session.connected) {
        $('connection-settings').open = false;
        session.connected = true;
      }
      text('connection-status', 'Đã kết nối phiên avatar. Trang cập nhật mỗi 2 giây khi đang hiển thị.');
    } catch (error) {
      if (current(epoch)) {
        clearQueue();
        text('connection-status', 'Chưa cập nhật được phiên. Trang sẽ thử lại sau 2 giây.');
        text('queue-status', error.publicMessage || 'Mất kết nối hàng đợi. Hãy kiểm tra mạng.');
      }
    } finally {
      if (pollGeneration === epoch) pollGeneration = null;
      if (current(epoch)) schedule(epoch);
    }
  }
  async function submit(payload) {
    if (!session || busy) return;
    const epoch = generation;
    busy = true;
    updateButtons();
    text('send-status', 'Đang gửi bình luận mô phỏng…');
    try {
      const data = await api('/api/comments', payload, epoch);
      if (data && current(epoch)) {
        const state = data.status === 'duplicate' ? 'Đã có bình luận này; không thêm lượt mới' : 'Đã nhận bình luận';
        text('send-status', `${state}. Lượt: ${data.request_id}. ${labels[data.record_status] || 'Đang chờ cập nhật trạng thái'}.`);
        refresh(epoch);
      }
    } catch (error) {
      if (current(epoch)) text('send-status', error.publicMessage || 'Mất kết nối: chưa biết server đã nhận hay chưa. Kiểm tra hàng đợi hoặc bấm “Gửi lại cùng bình luận” để giữ nguyên ID.');
    } finally { if (current(epoch)) { busy = false; updateButtons(); } }
  }
  async function control(action, requestId) {
    if (!session || busy) return;
    const epoch = generation;
    const payload = { sessionid: session.sid, action };
    if (requestId) payload.request_id = requestId;
    busy = true;
    updateButtons();
    text('send-status', 'Đang gửi điều khiển…');
    try {
      const data = await api('/api/comment-controls', payload, epoch);
      if (data && current(epoch)) {
        text('send-status', data.status === 'stopping' ? 'Đã yêu cầu dừng lượt. Chờ server dọn âm thanh trước lượt tiếp theo.' : 'Server đã nhận điều khiển. Kiểm tra trạng thái hàng đợi.');
        refresh(epoch);
      }
    } catch (error) {
      if (current(epoch)) text('send-status', error.publicMessage || 'Mất kết nối khi điều khiển. Kiểm tra hàng đợi trước khi thao tác lại.');
    } finally { if (current(epoch)) { busy = false; updateButtons(); } }
  }
  $('connection-form').addEventListener('submit', event => {
    event.preventDefault();
    const sid = $('sessionid').value.trim();
    if (!sid || sid.length > 128) { text('connection-status', 'Nhập SID đang hoạt động, tối đa 128 ký tự.'); return; }
    disconnect();
    session = { sid, token: $('token').value, liveId: `operator-${uniqueId()}` };
    text('connection-status', 'Đang kiểm tra SID và quyền truy cập…');
    updateButtons();
    return refresh();
  });
  for (const id of ['sessionid', 'token']) $(id).addEventListener('input', () => disconnect());
  $('disconnect').addEventListener('click', () => disconnect(true));
  $('comment-form').addEventListener('submit', event => {
    event.preventDefault();
    if (!session || busy) return;
    const value = $('comment').value.trim();
    if (!value || Array.from(value).length > 500) { text('send-status', 'Nhập bình luận từ 1 đến 500 ký tự.'); return; }
    lastPayload = Object.freeze({ sessionid: session.sid, source: 'simulated', live_id: session.liveId,
      comment_id: uniqueId(), text: value, created_at: new Date().toISOString() });
    return submit(lastPayload);
  });
  $('replay').addEventListener('click', () => { if (lastPayload) return submit(lastPayload); });
  $('pause-intake').addEventListener('click', () => { if (snapshot) return control(snapshot.intake_paused ? 'resume_intake' : 'pause_intake'); });
  $('pause-processing').addEventListener('click', () => { if (snapshot) return control(snapshot.processing_paused ? 'resume_processing' : 'pause_processing'); });
  document.addEventListener('visibilitychange', () => { clearTimer(); if (!document.hidden && session) refresh(); });
  window.addEventListener('pagehide', () => disconnect(true));
  disconnect(true);
})();
