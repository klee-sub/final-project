cd /root/dataset
yolo detect train model=yolo26n.pt data=data.yaml imgsz=960 epochs=60 batch=32 workers=12 patience=15 \
  fliplr=0 degrees=0 mosaic=0.5 scale=0.4 translate=0.1 hsv_h=0.02 hsv_s=0.5 hsv_v=0.4 \
  project=/root/runs name=claude exist_ok=True plots=True > /root/train.log 2>&1
yolo detect val model=/root/runs/claude/weights/best.pt data=data.yaml split=test imgsz=960 batch=32 project=/root/runs name=test exist_ok=True > /root/test.log 2>&1
echo DONE >> /root/test.log
