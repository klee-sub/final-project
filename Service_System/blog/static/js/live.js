const api = '/api_root/Session/';
const $ = id => document.getElementById(id);
const video = $('video');
const controls = document.querySelectorAll('[data-keys], #text *, #nl *');
let pc, input, nl, session;

const setState = text => { $('state').textContent = text; };
const sleep = ms => new Promise(r => setTimeout(r, ms));

function request(url, method = 'GET', body) {
  return fetch(url, {
    method,
    keepalive: true,
    headers: {'Content-Type': 'application/json', 'X-CSRFToken': LIVE.csrf},
    body: body && JSON.stringify(body),
  }).then(r => r.json());
}

const patch = state => session && request(`${api}${session}/`, 'PATCH', {state});

function enable(on) {
  controls.forEach(el => { el.disabled = !on; });
  $('connect').disabled = on;
  $('disconnect').disabled = !on;
}

async function relayType() {
  const stats = await pc.getStats();
  let pair;
  stats.forEach(s => { if (s.type === 'transport') pair = stats.get(s.selectedCandidatePairId); });
  return pair && stats.get(pair.localCandidateId).candidateType === 'relay' ? '중계' : 'P2P';
}

async function connect() {
  $('connect').disabled = true;
  setState('연결 요청');
  session = (await request(api, 'POST', {edge: LIVE.edge})).id;

  let s;
  for (let i = 0; i < 60; i++) {
    s = await request(`${api}${session}/`);
    if (s.state !== 'requested') break;
    await sleep(1000);
  }
  if (s.state !== 'offered') return fail();

  setState('연결 중');
  pc = new RTCPeerConnection({iceServers: s.ice_servers});
  pc.ontrack = e => { video.srcObject = e.streams[0] || new MediaStream([e.track]); };
  pc.ondatachannel = e => {
    if (e.channel.label === 'input') input = e.channel;
    if (e.channel.label === 'nl') {
      nl = e.channel;
      nl.onmessage = m => { const s = JSON.parse(m.data); $('nl-status').textContent = `${{running: '실행 중', done: '완료', error: '오류'}[s.state]}: ${s.msg}`; };
    }
  };
  pc.onconnectionstatechange = async () => {
    if (pc.connectionState === 'connected') {
      patch('connected');
      enable(true);
      setState(`연결됨 (${await relayType()})`);
    } else if (pc.connectionState === 'failed') {
      fail();
    }
  };
  await pc.setRemoteDescription({type: 'offer', sdp: s.offer_sdp});
  await pc.setLocalDescription(await pc.createAnswer());
  await Promise.race([
    new Promise(r => pc.addEventListener('icegatheringstatechange', () => pc.iceGatheringState === 'complete' && r())),
    sleep(5000),
  ]);
  await request(`${api}${session}/answer/`, 'PUT', {sdp: pc.localDescription.sdp});
}

function close(state, text) {
  patch(state);
  if (pc) pc.close();
  pc = input = nl = session = null;
  video.srcObject = null;
  enable(false);
  setState(text);
}

const fail = () => close('failed', '연결 실패');
const send = (msg, channel = input) => channel && channel.readyState === 'open' && channel.send(JSON.stringify(msg));

function position(e) {
  const r = video.getBoundingClientRect();
  const scale = Math.min(r.width / video.videoWidth, r.height / video.videoHeight);
  const w = video.videoWidth * scale, h = video.videoHeight * scale;
  const clamp = v => Math.min(1, Math.max(0, v));
  return {t: 'moveTo', x: clamp((e.clientX - r.left - (r.width - w) / 2) / w), y: clamp((e.clientY - r.top - (r.height - h) / 2) / h)};
}

const button = e => ['left', 'middle', 'right'][e.button];

$('connect').onclick = connect;
$('disconnect').onclick = () => close('closed', '연결 종료');
window.addEventListener('pagehide', () => patch('closed'));

video.addEventListener('mousemove', e => send(position(e)));
video.addEventListener('mousedown', e => { video.focus(); send(position(e)); send({t: 'down', btn: button(e)}); });
video.addEventListener('mouseup', e => send({t: 'up', btn: button(e)}));
video.addEventListener('contextmenu', e => e.preventDefault());
video.addEventListener('wheel', e => { e.preventDefault(); send({t: 'scroll', dy: Math.sign(e.deltaY)}); });
video.addEventListener('keydown', e => { e.preventDefault(); send({t: 'key', key: e.key.toLowerCase()}); });

document.querySelectorAll('[data-keys]').forEach(b => {
  b.onclick = () => {
    const keys = b.dataset.keys.split(',');
    send(keys.length > 1 ? {t: 'combo', keys} : {t: 'key', key: keys[0]});
  };
});

$('text').onsubmit = e => {
  e.preventDefault();
  const field = e.target.querySelector('input');
  send({t: 'text', s: field.value});
  field.value = '';
};

$('nl').onsubmit = e => {
  e.preventDefault();
  const field = e.target.querySelector('input');
  send({t: 'cmd', id: crypto.randomUUID(), text: field.value}, nl);
  $('nl-status').textContent = `요청: ${field.value}`;
  field.value = '';
};
