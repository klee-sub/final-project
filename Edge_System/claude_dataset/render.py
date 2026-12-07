import glob, json, os, random, subprocess, sys
from multiprocessing import Pool
from functools import lru_cache
from fontTools.ttLib import TTCollection, TTFont
from PIL import Image, ImageDraw, ImageFont

CLASSES = ['claude_permission', 'claude_idle', 'claude_working', 'claude_error']
FONTS = {
    'train': ['/System/Library/Fonts/Menlo.ttc', '/System/Library/Fonts/Monaco.ttf', '/System/Library/Fonts/SFNSMono.ttf',
              os.path.expanduser('~/Library/Fonts/HackNerdFontMono-Regular.ttf'), '/System/Library/Fonts/Supplemental/Andale Mono.ttf'],
    'test': ['/System/Library/Fonts/Supplemental/PTMono.ttc', os.path.expanduser('~/Library/Fonts/SauceCodeProNerdFontMono-Regular.ttf')],
}
ANSI = ['black', 'red', 'green', 'brown', 'blue', 'magenta', 'cyan', 'white']
THEMES = {
    'train': [
        ('#1e1e1e', '#d4d4d4', ['#000000', '#cd3131', '#0dbc79', '#e5e510', '#2472c8', '#bc3fbc', '#11a8cd', '#e5e5e5']),
        ('#ffffff', '#1f1f1f', ['#000000', '#c91b00', '#00a600', '#c7c400', '#0225c7', '#c930c7', '#00c5c7', '#c7c7c7']),
        ('#002b36', '#839496', ['#073642', '#dc322f', '#859900', '#b58900', '#268bd2', '#d33682', '#2aa198', '#eee8d5']),
        ('#282a36', '#f8f8f2', ['#21222c', '#ff5555', '#50fa7b', '#f1fa8c', '#bd93f9', '#ff79c6', '#8be9fd', '#f8f8f2']),
    ],
    'test': [
        ('#2e3440', '#d8dee9', ['#3b4252', '#bf616a', '#a3be8c', '#ebcb8b', '#81a1c1', '#b48ead', '#88c0d0', '#e5e9f0']),
        ('#fdf6e3', '#657b83', ['#073642', '#dc322f', '#859900', '#b58900', '#268bd2', '#d33682', '#2aa198', '#eee8d5']),
    ],
}


FALLBACK = ['/System/Library/Fonts/Menlo.ttc', '/System/Library/Fonts/Apple Symbols.ttf', os.path.expanduser('~/Library/Fonts/HackNerdFontMono-Regular.ttf')]


@lru_cache(None)
def load(path, size):
    return ImageFont.truetype(path, size)


@lru_cache(None)
def glyphs(path):
    fonts = TTCollection(path).fonts if path.endswith('.ttc') else [TTFont(path)]
    return set(fonts[0].getBestCmap())


def label(shot):
    for row in shot['cells']:
        line = ''.join(c[0] for c in row)
        if 'iiiusi0n' in line:
            i = line.index('iiiusi0n')
            for k, ch in enumerate('user5682'):
                row[i + k][0] = ch
    t = '\n'.join(''.join(c[0] for c in r) for r in shot['cells'])
    if 'Do you want to' in t:
        return 'claude_permission'
    if 'esc to interrupt' in t:
        return 'claude_working'
    if 'issue with the selected model' in t or 'Not logged in' in t:
        return 'claude_error'
    return 'claude_idle'


def color(c, theme, default):
    if c == 'default':
        return default
    if c in ANSI:
        return theme[2][ANSI.index(c)]
    if len(c) == 6:
        return '#' + c
    return default


def terminal(cells, font_path, size, theme):
    font = load(font_path, size)
    w = int(font.getlength('M')) or size // 2
    h = int(size * 1.3)
    rows, cols = len(cells), len(cells[0])
    pad, bar = 8, 26
    im = Image.new('RGB', (cols * w + pad * 2, rows * h + pad * 2 + bar), theme[0])
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, im.width, bar), fill=random.choice(['#3c3c3c', '#e8e8e8', '#2b2b2b', '#d6d6d6']))
    for i, c in enumerate(['#ff5f57', '#febc2e', '#28c840']):
        d.ellipse((10 + i * 20, 8, 22 + i * 20, 20), fill=c)
    for y, row in enumerate(cells):
        for x, (ch, fg, bg, bold, rev) in enumerate(row):
            fgc, bgc = color(fg, theme, theme[1]), color(bg, theme, theme[0])
            if rev:
                fgc, bgc = bgc, fgc
            px, py = pad + x * w, bar + pad + y * h
            if bgc != theme[0]:
                d.rectangle((px, py, px + w, py + h), fill=bgc)
            if ch.strip():
                f = font if ord(ch[0]) in glyphs(font_path) else next((load(p, size) for p in FALLBACK if ord(ch[0]) in glyphs(p)), font)
                d.text((px, py), ch, font=f, fill=fgc)
    return im


def shell_cells(text, cols, rows):
    lines = [l[:cols].ljust(cols) for l in text.splitlines()][-rows:]
    lines += [' ' * cols] * (rows - len(lines))
    return [[[ch, 'default', 'default', False, False] for ch in l] for l in lines]


def compose(bg_path, windows, font, theme):
    W = random.choice([1280, 1440, 1536, 1600, 1920])
    H = int(W * random.choice([0.5625, 0.625]))
    canvas = Image.open(bg_path).convert('RGB').resize((W, H))
    boxes = []
    for cells, cls in windows:
        term = terminal(cells, font, random.choice([11, 12, 13, 14, 16]), theme)
        scale = random.uniform(0.35, 1.0) * min(W / term.width, H / term.height)
        term = term.resize((max(1, int(term.width * scale)), max(1, int(term.height * scale))))
        x, y = random.randint(0, W - term.width), random.randint(0, H - term.height)
        canvas.paste(term, (x, y))
        if cls is not None:
            boxes.append((cls, x, y, term.width, term.height))
    return canvas, [(CLASSES.index(c), (x + w / 2) / W, (y + h / 2) / H, w / W, h / H) for c, x, y, w, h in boxes]


JOB = None


def init(job):
    global JOB
    JOB = job


def make(i):
    out, split, by, pool, bgp, fonts, themes, texts = JOB
    random.seed(f'{split}{i}')
    windows = []
    r = random.random()
    if r < 0.85:
        cls = CLASSES[i % len(CLASSES)]
        s = random.choice(by[cls] or pool)
        windows.append((s['cells'], s['label']))
    if r > 0.6:
        cols, rows = random.choice([(80, 24), (100, 30), (120, 36)])
        windows.insert(0, (shell_cells(random.choice(texts), cols, rows), None))
    im, labels = compose(random.choice(bgp), windows, random.choice(fonts), random.choice(themes))
    im.save(f'{out}/images/{split}/{i:05d}.jpg', quality=88)
    open(f'{out}/labels/{split}/{i:05d}.txt', 'w').write(''.join(f'{c} {x:.6f} {y:.6f} {w:.6f} {h:.6f}\n' for c, x, y, w, h in labels))


def main(out, n_train, n_val, n_test):
    random.seed(0)
    shots = [s for f in sys.argv[5:] for s in json.load(open(f))]
    for s in shots:
        s['label'] = label(s)
    random.shuffle(shots)
    test_shots = [s for c in CLASSES for s in [x for x in shots if x['label'] == c][: max(2, sum(x['label'] == c for x in shots) // 6)]]
    train_shots = [s for s in shots if s not in test_shots]
    bgs = sorted(glob.glob('bg/*.jpg'))
    test_bgs = [b for b in bgs if 'gitlab' in b or 'forum' in b]
    train_bgs = [b for b in bgs if b not in test_bgs]
    texts = [subprocess.run(c, shell=True, capture_output=True, text=True).stdout + subprocess.run(c, shell=True, capture_output=True, text=True).stderr for c in [
        'ls -la /usr/bin | head -60', 'cal 2026', 'seq 1 80 | paste - - - -', 'git log --oneline -60 2>/dev/null',
        'python3 -c "import json; json.loads(\'{bad\')"', 'man ls 2>/dev/null | col -b | head -60', 'ls -R /System/Library/Fonts | head -60',
        'python3 -m pip list 2>/dev/null | head -60', 'df -h', 'echo; uname -a; sw_vers']]
    for split, n, pool, bgp, fonts, themes in [('train', n_train, train_shots, train_bgs, FONTS['train'], THEMES['train']),
                                               ('val', n_val, train_shots, train_bgs, FONTS['train'], THEMES['train']),
                                               ('test', n_test, test_shots, test_bgs, FONTS['test'], THEMES['test'])]:
        os.makedirs(f'{out}/images/{split}', exist_ok=True)
        os.makedirs(f'{out}/labels/{split}', exist_ok=True)
        by = {c: [s for s in pool if s['label'] == c] for c in CLASSES}
        with Pool(8, initializer=init, initargs=((out, split, by, pool, bgp, fonts, themes, texts),)) as p:
            p.map(make, range(n))
        print(split, n, {c: len(v) for c, v in by.items()}, flush=True)
    open(f'{out}/data.yaml', 'w').write(f'path: .\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n' + ''.join(f'  {i}: {c}\n' for i, c in enumerate(CLASSES)))


if __name__ == '__main__':
    main(sys.argv[1], *map(int, sys.argv[2:5]))
