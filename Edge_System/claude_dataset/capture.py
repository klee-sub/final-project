import json, os, sys, time, pexpect, pyte

OUT = sys.argv[1]
WORK = sys.argv[2]
shots = []

class Session:
    def __init__(self, cols, rows, args=(), env=None):
        self.screen = pyte.Screen(cols, rows)
        self.stream = pyte.ByteStream(self.screen)
        self.p = pexpect.spawn('claude', ['--permission-mode', 'default', *args], cwd=WORK, dimensions=(rows, cols),
                               env=env or {**os.environ, 'TERM': 'xterm-256color'})
    def pump(self, t):
        end = time.time() + t
        while time.time() < end:
            try: self.stream.feed(self.p.read_nonblocking(65536, timeout=0.2))
            except pexpect.TIMEOUT: pass
            except pexpect.EOF: return
    def text(self):
        return '\n'.join(self.screen.display)
    def until(self, cond, t):
        end = time.time() + t
        while time.time() < end and not cond(self.text()):
            self.pump(0.5)
        return cond(self.text())
    def shot(self, label):
        b = self.screen.buffer
        cells = [[[c.data, c.fg, c.bg, c.bold, c.reverse] for c in (b[y][x] for x in range(self.screen.columns))] for y in range(self.screen.lines)]
        shots.append({'label': label, 'cols': self.screen.columns, 'rows': self.screen.lines, 'cells': cells})
        print(label, self.screen.columns, self.screen.lines, flush=True)
    def type(self, s):
        self.p.send(s); self.pump(0.5); self.p.send('\r')
    def close(self):
        self.p.terminate(force=True)

working = lambda t: 'esc to interrupt' in t
permission = lambda t: 'Do you want to' in t
SIZES = [(80, 24), (100, 30), (120, 36), (140, 42), (90, 40), (160, 45)]
PERM = ['run `ls /tmp | head -3` using Bash', 'use Bash to run `date`', 'create a file named notes{i}.txt containing hello',
        'use Bash to run `echo build {i}`', 'fetch https://example.com and summarize in one line', 'use Bash to run `whoami`']
WORK_P = ['write a 150-word story about a robot named R{i}', 'explain TCP handshake in 120 words', 'list 30 prime numbers with one sentence each']
QA = ['say hi in one word', 'what is {i} plus 2? one word', 'name a color']

for i, (cols, rows) in enumerate(SIZES):
    s = Session(cols, rows)
    s.until(lambda t: '❯' in t, 20); s.pump(1); s.shot('claude_idle')
    s.type(QA[i % 3].format(i=i)); s.until(working, 15); s.pump(0.3); s.shot('claude_working')
    s.until(lambda t: not working(t), 60); s.pump(1); s.shot('claude_idle')
    for j in range(2):
        s.type(PERM[(i * 2 + j) % len(PERM)].format(i=i))
        if s.until(permission, 60):
            s.pump(1); s.shot('claude_permission')
            s.p.send('\x1b'); s.until(lambda t: not permission(t), 10); s.pump(2); s.shot('claude_idle')
    s.type(WORK_P[i % 3].format(i=i))
    if s.until(working, 15):
        for k in range(3):
            s.pump(2); s.shot('claude_working')
    s.p.send('\x1b'); s.pump(3); s.shot('claude_idle')
    s.close()
    json.dump(shots, open(OUT, 'w'))

for i, (cols, rows) in enumerate(SIZES[:4]):
    s = Session(cols, rows, ['--model', f'claude-nonexistent-{i}'])
    s.until(lambda t: '❯' in t, 20); s.pump(1)
    s.type(QA[i % 3].format(i=i)); s.until(lambda t: 'rror' in t or 'not' in t.lower() and 'model' in t.lower(), 40); s.pump(2); s.shot('claude_error')
    s.close()
    json.dump(shots, open(OUT, 'w'))
