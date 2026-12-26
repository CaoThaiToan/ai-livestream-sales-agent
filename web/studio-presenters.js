// A preset contains only presentation settings. No comments, samples or tokens.
const $ = id => document.getElementById(id);
const storageKey = 'studio.presenters.v1';
const dialog = $('presenters');
const listen = $('hear-voice');
let catalog, current, pending, player, sampleUrl;
let presets = [];
const portrait = new Map();
const host = id => catalog.hosts.find(item => item.id === id);
const defaults = () => {
  const mc = host(catalog.default) || catalog.hosts[0];
  return {host: mc.id, voice: mc.voice, speed: 1, fallback: true};
};
const valid = value => value && host(value.host) && Object.hasOwn(catalog.voices, value.voice) &&
  catalog.speeds.includes(value.speed);
const settings = ({host, voice, speed, fallback}) => ({host, voice, speed, fallback: fallback !== false});
export function voiceIssue(code) {
  if (code.endsWith(' quota')) return 'Viettel báo hết hạn mức';
  if (code.endsWith(' token')) return 'Viettel báo lỗi khóa';
  if (code === 'HTTP 401' || code === 'HTTP 403') return 'Viettel từ chối truy cập';
  if (code === 'HTTP 429') return 'Viettel giới hạn yêu cầu';
  return code.startsWith('HTTP ') ? 'Viettel ' + code : 'Viettel chưa trả được âm thanh';
}
const speedLabel = value => String(value).replace('.', ',') + '×';

export function selectedPresenter() {
  return current;
}
export function lockPresenter(active) {
  $('presenter-bar').hidden = active || !current;
}
function showSelection() {
  const mc = host(current.host);
  $('avatar').poster = $('presenter-photo').src = portrait.get(mc.id);
  $('presenter-name').textContent = $('stage-name').textContent = mc.name;
  $('presenter-voice').textContent = catalog.voices[current.voice] + ' · ' + speedLabel(current.speed) +
    (current.fallback ? ' · Dự phòng Microsoft Edge' : '');
}

function save(selection, entries) {
  try {
    localStorage.setItem(storageKey, JSON.stringify({current: selection, presets: entries}));
    return true;
  } catch {
    $('preset-note').textContent = 'Trình duyệt không cho lưu. Bạn vẫn có thể dùng lựa chọn trong lần mở này.';
    return false;
  }
}

function stopSample(message = 'Dùng hạn mức Viettel của bạn.') {
  pending?.abort();
  pending = null;
  player?.pause();
  player = null;
  if (sampleUrl) URL.revokeObjectURL(sampleUrl);
  sampleUrl = null;
  listen.querySelector('span').textContent = 'Nghe thử';
  $('sample-hint').textContent = message;
}
function draft() {
  return {host: dialog.querySelector('input:checked').value, voice: $('voice').value,
    speed: Number($('voice-speed').value), fallback: $('voice-backup').checked};
}
function edit(value) {
  stopSample();
  for (const radio of dialog.querySelectorAll('input[type=radio]')) radio.checked = radio.value === value.host;
  $('voice').value = value.voice;
  $('voice-speed').value = value.speed;
  $('voice-backup').checked = value.fallback !== false;
  $('preset-name').value = '';
  $('preset-note').textContent = '';
}
function listPresets() {
  $('preset-list').replaceChildren(new Option('Chọn cấu hình đã lưu', ''),
    ...presets.map((value, i) => new Option(value.name, i)));
  $('preset-list').parentElement.hidden = !presets.length;
  $('remove-preset').hidden = true;
}

export async function setupPresenters(api, headers) {
  catalog = await api('/api/studio/hosts');
  const choices = catalog.hosts.length ? catalog.hosts : [{id: ''}];
  await Promise.all(choices.map(async mc => {
    const query = mc.id ? '?host=' + encodeURIComponent(mc.id) : '';
    const response = await fetch('/api/studio/preview' + query, {headers});
    if (response.ok) portrait.set(mc.id, URL.createObjectURL(await response.blob()));
  }));
  if (!catalog.hosts.length) {
    if (!portrait.has('')) throw new Error();
    $('avatar').poster = portrait.get('');
    return;
  }
  catalog.hosts = catalog.hosts.filter(mc => portrait.has(mc.id));
  if (!catalog.hosts.length) throw new Error();
  for (const mc of catalog.hosts) {
    const label = document.createElement('label');
    const radio = document.createElement('input');
    radio.type = 'radio';
    radio.name = 'host';
    radio.value = mc.id;
    radio.onchange = () => { $('voice').value = mc.voice; stopSample(); };
    const image = new Image();
    image.alt = '';
    image.src = portrait.get(mc.id);
    const name = document.createElement('span');
    name.textContent = mc.name;
    const detail = document.createElement('small');
    detail.textContent = mc.detail;
    label.append(radio, image, name, detail);
    $('host-list').append(label);
  }
  for (const [id, title] of Object.entries(catalog.voices)) $('voice').add(new Option(title, id));
  for (const speed of catalog.speeds) $('voice-speed').add(new Option(speedLabel(speed), speed));
  current = defaults();
  try {
    const saved = JSON.parse(localStorage.getItem(storageKey));
    if (valid(saved?.current)) current = settings(saved.current);
    if (Array.isArray(saved?.presets)) {
      presets = saved.presets.filter(p => valid(p) && typeof p.name === 'string' && p.name.trim());
    }
  } catch { /* Keep defaults when storage is unavailable. */ }
  showSelection();
  $('edit-presenter').onclick = () => { listPresets(); edit(current); dialog.showModal(); };
  $('dismiss-picker').onclick = () => dialog.close();
  dialog.onclose = () => stopSample();
  $('reset-presenter').onclick = () => { listPresets(); edit(defaults()); };
  $('preset-list').onchange = event => {
    const index = event.target.value;
    $('remove-preset').hidden = index === '';
    edit(presets[index] || current);
  };
  $('remove-preset').onclick = () => {
    const index = $('preset-list').value;
    if (index === '' || !confirm('Xóa cấu hình “' + presets[index].name + '”?')) return;
    const entries = presets.filter((_, i) => i !== Number(index));
    if (!save(current, entries)) return;
    presets = entries;
    listPresets();
    edit(current);
  };
  $('apply-presenter').onclick = () => {
    const name = $('preset-name').value.trim();
    if (name && presets.some(p => p.name === name)) {
      $('preset-note').textContent = 'Tên này đã được dùng. Hãy chọn tên khác.';
      return;
    }
    const selection = draft();
    const entries = name ? [...presets, {...selection, name}] : presets;
    if (!save(selection, entries) && name) {
      $('preset-name').value = '';
      return;
    }
    current = selection;
    presets = entries;
    showSelection();
    dialog.close();
  };
  for (const id of ['voice', 'voice-speed', 'voice-backup', 'sample-text']) $(id).oninput = () => stopSample();
  listen.onclick = async () => {
    if (pending || player) return stopSample();
    const text = $('sample-text').value.trim();
    if (!text) return stopSample('Nhập một câu để nghe thử.');
    const controller = new AbortController();
    pending = controller;
    const {voice, speed, fallback} = draft();
    listen.querySelector('span').textContent = 'Hủy';
    $('sample-hint').textContent = 'Đang tạo giọng…';
    try {
      const response = await fetch('/api/studio/voice-sample', {
        method: 'POST', headers: {...headers, 'Content-Type': 'application/json'},
        signal: controller.signal, body: JSON.stringify({text, voice, speed, fallback}),
      });
      if (pending !== controller) return;
      const issue = response.headers.get('X-Studio-Viettel');
      const backup = response.headers.get('X-Studio-Voice');
      if (!response.ok && issue) return stopSample(voiceIssue(issue) +
        (backup ? ' · Giọng dự phòng cũng gặp lỗi.' : ' · Hãy bật giọng dự phòng.'));
      if (!response.ok) throw new Error();
      const audio = await response.blob();
      if (pending !== controller) return;
      sampleUrl = URL.createObjectURL(audio);
      player = new Audio(sampleUrl);
      player.onended = () => { if (pending === controller) stopSample(); };
      listen.querySelector('span').textContent = 'Dừng';
      $('sample-hint').textContent = backup ? voiceIssue(issue) +
        (backup === 'local' ? ' · Giọng máy ngoại tuyến' : ' · Đang dùng Microsoft Edge')
        : catalog.voices[voice] + ' · ' + speedLabel(speed);
      await player.play();
    } catch {
      if (pending === controller) stopSample('Không nghe được mẫu. Kiểm tra âm thanh, khóa và hạn mức Viettel.');
    }
  };
}
