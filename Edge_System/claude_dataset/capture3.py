import json, os, sys, random
exec(open('capture.py').read().split('for i, (cols, rows) in enumerate(SIZES):')[0])
random.seed(3)
SIZES3 = [(80, 24), (88, 30), (100, 30), (112, 32), (120, 36), (128, 40), (144, 44), (160, 48), (96, 44), (180, 50)]
PERMS = ['use Bash to run `mkdir -p build_{i} && touch build_{i}/out.txt`', 'use Bash to run `rm -f tmp_{i}.log`', 'use Bash to run `npm init -y`',
         'use Bash to run `curl -s https://example.com | head -5`', 'edit notes{k}.txt to say goodbye instead of hello', 'create src/app_{i}.js exporting a function add(a, b)',
         'fetch https://www.python.org and tell me the page title', 'use Bash to run `git init repo_{i}`', 'use Bash to run `python3 -c "print({i}*7)"`',
         'write a shell script deploy_{i}.sh that echoes deploying', 'use Bash to run `chmod +x run_{i}.sh`', 'fetch https://httpbin.org/json']
WORKS = ['write a detailed 300-word essay about distributed systems', 'explain quicksort step by step with an example of 12 numbers',
         'write a python function for dijkstra with comments and explain it', 'compare 5 sorting algorithms in a markdown table with explanations',
         'summarize the history of the internet in 250 words', 'write 20 haiku about the ocean']
for f in range(6): open(os.path.join(WORK, f'notes{f}.txt'), 'w').write('hello\n')
for i in range(24):
    cols, rows = SIZES3[i % len(SIZES3)]
    s = Session(cols, rows)
    s.until(lambda t: '❯' in t, 20); s.pump(1)
    if i % 2 == 0:
        s.type(WORKS[i // 2 % len(WORKS)])
        if s.until(working, 20):
            for k in range(6):
                s.pump(1.5)
                if working(s.text()): s.shot('claude_working')
        s.until(lambda t: not working(t), 90); s.pump(1); s.shot('claude_idle')
    s.type(random.choice(PERMS).format(i=i, k=i % 6))
    if s.until(permission, 60):
        s.pump(1); s.shot('claude_permission')
        s.p.send('\x1b'); s.pump(3); s.shot('claude_idle')
    s.close(); json.dump(shots, open(sys.argv[1], 'w'))
