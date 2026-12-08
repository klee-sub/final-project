import sys
import time

import mss
import numpy as np
from ultralytics import YOLO

from changedetection import ChangeDetection

model = YOLO(sys.argv[1] if len(sys.argv) > 1 else 'claude.pt')
names = [model.names[i] for i in range(len(model.names))]
cd = ChangeDetection(names)
screen = mss.MSS()

while True:
    frame = np.ascontiguousarray(np.asarray(screen.grab(screen.monitors[1]))[:, :, :3])
    result = model.predict(frame, imgsz=960, conf=0.5, verbose=False)[0]
    print(time.strftime('%X'), result.verbose())
    detected = [0.0] * len(names)
    for c, p in zip(result.boxes.cls.tolist(), result.boxes.conf.tolist()):
        if names[int(c)] != 'claude_working':
            detected[int(c)] = max(detected[int(c)], p)
    cd.add(names, detected, None, result.plot())
    time.sleep(1)
