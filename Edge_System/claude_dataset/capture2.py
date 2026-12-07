import json, os, sys, random
sys.argv += []
exec(open('capture.py').read().split('for i, (cols, rows) in enumerate(SIZES):')[0])
random.seed(1)
CMDS = ['ls -la', 'pwd', 'uname -a', 'df -h | head -3', 'echo ready', 'ps aux | head -3', 'cat /etc/hosts', 'git status', 'python3 --version', 'env | head -3', 'du -sh .', 'touch build.log']
FILES = ['create a file named {n}.py with a hello world function', 'write a README.md saying project {n}', 'create config_{n}.json with {{"debug": true}}']
SIZES2 = [(80, 24), (96, 28), (100, 30), (110, 34), (120, 36), (132, 40), (140, 42), (160, 48), (90, 40), (104, 50)]
for i in range(20):
    cols, rows = SIZES2[i % len(SIZES2)]
    s = Session(cols, rows)
    s.until(lambda t: '❯' in t, 20); s.pump(1)
    prompt = f'use Bash to run `{random.choice(CMDS)}`' if i % 3 else random.choice(FILES).format(n=f'm{i}')
    s.type(prompt)
    if s.until(permission, 60):
        s.pump(1); s.shot('claude_permission')
        s.p.send('\x1b[B'); s.pump(0.6); s.shot('claude_permission')
    s.close(); json.dump(shots, open(sys.argv[1], 'w'))
for i in range(10):
    cols, rows = SIZES2[i % len(SIZES2)]
    s = Session(cols, rows, ['--model', random.choice(['opus-9', 'gpt-claude', f'claude-x-{i}', 'sonnet-legacy-0'])])
    s.until(lambda t: '❯' in t, 20); s.pump(1)
    s.type(random.choice(QA).format(i=i)); s.until(lambda t: 'issue with the selected model' in t, 40); s.pump(1.5); s.shot('claude_error')
    s.close(); json.dump(shots, open(sys.argv[1], 'w'))
env = {k: v for k, v in os.environ.items() if k in ('PATH', 'TERM', 'LANG')}
env.update(HOME=os.path.expanduser('~'), TERM='xterm-256color')
for i in range(4):
    cols, rows = SIZES2[(i * 3) % len(SIZES2)]
    s = Session(cols, rows, env=env)
    s.until(lambda t: '❯' in t, 20); s.pump(1)
    if 'trust' in s.text(): s.p.send('\x1b[B'); s.pump(0.5); s.p.send('\r'); s.pump(4)
    s.type(random.choice(QA).format(i=i)); s.until(lambda t: 'Not logged in' in t, 30); s.pump(1); s.shot('claude_error')
    s.close(); json.dump(shots, open(sys.argv[1], 'w'))
