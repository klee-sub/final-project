import asyncio
import json
import os
import tempfile
import time
from datetime import datetime

import av
import mss
import numpy as np
import requests
from aiortc import RTCConfiguration, RTCIceServer, RTCPeerConnection, RTCRtpSender, RTCSessionDescription, VideoStreamTrack
from pynput import keyboard, mouse

SERVER = os.environ['SERVER_URL'] + '/api_root'
HEADERS = {'Authorization': 'Token ' + os.environ['SERVER_TOKEN']}
KEYS = {'escape': 'esc', 'control': 'ctrl', 'meta': 'cmd', ' ': 'space', 'arrowup': 'up', 'arrowdown': 'down',
        'arrowleft': 'left', 'arrowright': 'right', 'pageup': 'page_up', 'pagedown': 'page_down'}
RECORD_SECONDS, RECORD_FPS = 600, 5

screen = mss.MSS()
monitor = screen.monitors[1]
pointer, typist = mouse.Controller(), keyboard.Controller()


def grab():
    return np.asarray(screen.grab(monitor))[:, :, :3]


class ScreenTrack(VideoStreamTrack):
    async def recv(self):
        pts, time_base = await self.next_timestamp()
        img = await asyncio.to_thread(grab)
        frame = av.VideoFrame.from_ndarray(img, format='bgr24').reformat(1280, img.shape[0] * 1280 // img.shape[1] // 2 * 2)
        frame.pts, frame.time_base = pts, time_base
        return frame


def key(name):
    name = KEYS.get(name, name)
    return getattr(keyboard.Key, name) if len(name) > 1 else name


def execute(msg):
    m = json.loads(msg)
    if m['t'] == 'moveTo':
        pointer.position = (monitor['left'] + m['x'] * monitor['width'], monitor['top'] + m['y'] * monitor['height'])
    elif m['t'] == 'move':
        pointer.move(m['dx'], m['dy'])
    elif m['t'] == 'down':
        pointer.press(getattr(mouse.Button, m['btn']))
    elif m['t'] == 'up':
        pointer.release(getattr(mouse.Button, m['btn']))
    elif m['t'] == 'click':
        pointer.click(getattr(mouse.Button, m['btn']), m.get('n', 1))
    elif m['t'] == 'scroll':
        pointer.scroll(0, -m['dy'])
    elif m['t'] == 'key':
        typist.tap(key(m['key']))
    elif m['t'] == 'combo':
        keys = [key(k) for k in m['keys']]
        for k in keys:
            typist.press(k)
        for k in reversed(keys):
            typist.release(k)
    elif m['t'] == 'text':
        typist.type(m['s'])


async def command(channel, msg):
    m = json.loads(msg)
    status = lambda state, text: channel.send(json.dumps({'t': 'status', 'id': m['id'], 'state': state, 'msg': text}))
    status('running', m['text'])
    p = await asyncio.create_subprocess_exec('claude', '-p', m['text'], '--allowedTools', 'Bash', 'Read',
                                             cwd=os.path.expanduser('~'), stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    out, err = await p.communicate()
    status('done' if p.returncode == 0 else 'error', (out if p.returncode == 0 else err).decode().strip()[-500:])


def ice_servers():
    r = requests.post(
        f"https://rtc.live.cloudflare.com/v1/turn/keys/{os.environ['CF_REALTIME_APP_ID']}/credentials/generate-ice-servers",
        headers={'Authorization': 'Bearer ' + os.environ['CF_REALTIME_TOKEN']}, json={'ttl': 43200}, timeout=10)
    return r.json()['iceServers']


def api(method, path, **kwargs):
    return requests.request(method, SERVER + path, headers=HEADERS, timeout=10, **kwargs).json()


async def serve(sid):
    servers = ice_servers()
    pc = RTCPeerConnection(RTCConfiguration([RTCIceServer(**s) for s in servers]))
    transceiver = pc.addTransceiver(ScreenTrack(), direction='sendonly')
    transceiver.setCodecPreferences([c for c in RTCRtpSender.getCapabilities('video').codecs if c.mimeType == 'video/H264'])
    pc.createDataChannel('input').on('message', execute)
    nl = pc.createDataChannel('nl')
    nl.on('message', lambda msg: asyncio.ensure_future(command(nl, msg)))
    done = asyncio.Event()

    @pc.on('connectionstatechange')
    async def changed():
        if pc.connectionState in ('connected', 'failed'):
            api('PATCH', f'/Session/{sid}/', json={'state': pc.connectionState})
        if pc.connectionState in ('failed', 'closed'):
            done.set()

    await pc.setLocalDescription(await pc.createOffer())
    api('PUT', f'/Session/{sid}/offer/', json={'sdp': pc.localDescription.sdp, 'ice_servers': servers})
    while (s := api('GET', f'/Session/{sid}/'))['state'] == 'offered':
        await asyncio.sleep(1)
    if s['state'] == 'answered':
        await pc.setRemoteDescription(RTCSessionDescription(s['answer_sdp'], 'answer'))
        while not done.is_set() and api('GET', f'/Session/{sid}/')['state'] in ('answered', 'connected'):
            await asyncio.sleep(5)
    await pc.close()


def record_segment(path):
    out = av.open(path, 'w', format='mp4', options={'movflags': 'faststart'})
    stream = out.add_stream('libx264', rate=RECORD_FPS)
    stream.width, stream.height, stream.pix_fmt = 1280, monitor['height'] * 1280 // monitor['width'] // 2 * 2, 'yuv420p'
    start = time.time()
    for n in range(RECORD_SECONDS * RECORD_FPS):
        time.sleep(max(0, start + n / RECORD_FPS - time.time()))
        frame = av.VideoFrame.from_ndarray(grab(), format='bgr24').reformat(stream.width, stream.height, 'yuv420p')
        frame.pts = n
        out.mux(stream.encode(frame))
    out.mux(stream.encode())
    out.close()


async def record():
    while True:
        started = datetime.now().astimezone().isoformat()
        fd, path = tempfile.mkstemp(suffix='.mp4')
        os.close(fd)
        await asyncio.to_thread(record_segment, path)
        with open(path, 'rb') as f:
            api('POST', '/Recording/', data={'started': started, 'ended': datetime.now().astimezone().isoformat()}, files={'file': f})
        os.remove(path)


async def signal():
    task, current = None, None
    while True:
        for s in api('GET', '/edge/poll/'):
            if s['id'] == current:
                continue
            if task:
                task.cancel()
            task, current = asyncio.create_task(serve(s['id'])), s['id']
        await asyncio.sleep(2)


async def main():
    await asyncio.gather(signal(), record())


if __name__ == '__main__':
    asyncio.run(main())
