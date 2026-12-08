import collections
import glob
import sys
from pathlib import Path

import torch
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from models.common import DetectMultiBackend
from utils.dataloaders import LoadImages
from utils.general import non_max_suppression

STATES = ['claude_permission', 'claude_idle', 'claude_working', 'claude_error']
weights, data = sys.argv[1], sys.argv[2]
truth = {}
for p in sorted(glob.glob(f'{data}/images/test/*.jpg')):
    label = open(p.replace('images', 'labels').replace('.jpg', '.txt')).read().split()
    truth[p] = STATES[int(label[0])] if label else 'none'
claude = [p for p, t in truth.items() if t != 'none']

if Path(weights).name.startswith('yolov5'):
    model = DetectMultiBackend(weights)
    count, detected = collections.Counter(), 0
    for p in claude:
        for _, im, _, _, _ in LoadImages(p, img_size=640, stride=model.stride, auto=True):
            d = non_max_suppression(model(torch.from_numpy(im).float()[None] / 255), 0.25, 0.45)[0]
        detected += len(d) > 0
        count.update(model.names[int(c)] for c in d[:, 5].tolist())
    print(f'{weights}: test images with Claude Code {len(claude)}, images with any detection {detected}')
    print('  detections', count.most_common(6))
    print('  Claude Code states recognized', sum(count[s] for s in STATES))
else:
    model = YOLO(weights)
    result = collections.Counter()
    for p, t in truth.items():
        r = model.predict(p, imgsz=960, conf=0.5, verbose=False)[0]
        result[t, model.names[int(r.boxes.cls[r.boxes.conf.argmax()])] if len(r.boxes) else 'none'] += 1
    print(f'{weights}: classes {model.names}')
    print(f'  test images {len(truth)} (Claude Code {len(claude)}, none {len(truth) - len(claude)}), conf 0.5')
    print(f'  image accuracy {sum(v for (t, p), v in result.items() if t == p) / len(truth):.3f}')
    print(f'  false alarms on none {sum(v for (t, p), v in result.items() if t == "none" and p != "none")}/{len(truth) - len(claude)}')
    print('  errors', {f'{t}->{p}': v for (t, p), v in result.items() if t != p})
