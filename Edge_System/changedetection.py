import os
import cv2
import requests
from datetime import datetime


class ChangeDetection:
    result_prev = []
    HOST = os.environ['SERVER_URL']
    token = os.environ['SERVER_TOKEN']
    title = ''
    text = ''

    def __init__(self, names):
        self.result_prev = [0 for i in range(len(names))]

    def add(self, names, detected_current, save_dir, image):
        self.title = ''
        self.text = ''
        change_flag = 0
        i = 0
        while i < len(self.result_prev):
            if self.result_prev[i] == 0 and detected_current[i] > 0:
                change_flag = 1
                self.title = names[i]
                self.confidence = detected_current[i]
                self.text += names[i] + ", "
            i += 1

        self.result_prev = [int(c > 0) for c in detected_current]

        if change_flag == 1:
            self.send(image)

    def send(self, image):
        now = datetime.now().isoformat()
        _, jpeg = cv2.imencode('.jpg', image)
        data = {'title': self.title, 'text': self.text, 'confidence': self.confidence, 'created_date': now, 'published_date': now}
        files = {'image': ('capture.jpg', jpeg.tobytes(), 'image/jpeg')}
        res = requests.post(self.HOST + '/api_root/Post/', data=data, files=files,
                            headers={'Authorization': 'Token ' + self.token}, timeout=30)
        print(res, res.text)
