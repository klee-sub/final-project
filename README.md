# KHU Remote Desktop

AI 기반 원격 PC 모니터링 및 제어 시스템 (Edge, Service, Client)

## Service_System (Django, PythonAnywhere)
```
cd Service_System
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```
환경변수: `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_DEBUG`, `FIREBASE_CREDENTIALS`

## Edge_System (Python)
```
cd Edge_System
pip install ultralytics mss aiortc av pynput requests
python screen_detect.py   # Claude Code 상태 탐지, 알림 업로드
python remote.py          # 원격 접속(WebRTC), 화면 녹화
```
환경변수: `SERVER_URL`, `SERVER_TOKEN`, `CF_REALTIME_APP_ID`, `CF_REALTIME_TOKEN`
가중치 `claude.pt` 포함 (`claude_dataset/`로 생성, 학습)

## Client_System (Android)
```
cd Client_System
./gradlew installDebug -PserverUrl=https://klee.pythonanywhere.com
```
Gradle 속성: `serverUrl`, `firebaseAppId`, `firebaseApiKey`, `firebaseProjectId`, `firebaseSenderId`
