import cv2
import pyvirtualcam
from ultralytics import YOLO
import numpy as np
 
# Load TensorRT engine model
model = YOLO('runs/detect/sentinet_v111/weights/best.engine')
 
# Only our 7 custom ID card classes
SENSITIVE_CLASSES = [0, 1, 2, 3, 4, 5, 6]
 
def blur_region(frame, x1, y1, x2, y2):
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(frame.shape[1], x2), min(frame.shape[0], y2)
    if x2 <= x1 or y2 <= y1:
        return frame
    region = frame[y1:y2, x1:x2]
    blurred = cv2.GaussianBlur(region, (51, 51), 0)
    frame[y1:y2, x1:x2] = blurred
    return frame
 
# Open webcam
cap = cv2.VideoCapture(0)
width  = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
fps    = int(cap.get(cv2.CAP_PROP_FPS)) or 30
 
if not cap.isOpened():
    print('ERROR: Cannot open webcam!')
else:
    print('Webcam opened! Press Q to quit.')
 
# Tracking variables
last_boxes   = []
fade_counter = 0
frame_count  = 0
 
print(f'Starting virtual camera at {width}x{height} @ {fps}fps...')
 
with pyvirtualcam.Camera(width=width, height=height, fps=fps, backend='obs') as vcam:
    print(f'Virtual camera started: {vcam.device}')
    print('Now open Google Meet and select OBS Virtual Camera!')
 
    while cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
 
        frame_count += 1
 
        if frame_count % 2 == 0:
            results = model(frame, verbose=False, device=0)
            current_boxes = []
 
            for result in results:
                for box in result.boxes:
                    cls_id     = int(box.cls[0])
                    confidence = float(box.conf[0])
 
                    if cls_id in SENSITIVE_CLASSES and confidence > 0.35:
                        x1, y1, x2, y2 = map(int, box.xyxy[0])
                        frame_h, frame_w = frame.shape[:2]
                        box_w = x2 - x1
                        box_h = y2 - y1
 
                        if box_w < frame_w * 0.5 and box_h < frame_h * 0.5:
                            current_boxes.append((x1, y1, x2, y2, cls_id))
 
            if current_boxes:
                last_boxes   = current_boxes
                fade_counter = 8
 
            # FIX: Determine boxes_to_blur AND decrement fade_counter
            # in one place so it doesn't count down twice as slow
            if current_boxes:
                boxes_to_blur = current_boxes
            elif fade_counter > 0:
                boxes_to_blur = last_boxes
                fade_counter -= 1   # Only decrement on even (detection) frames
            else:
                boxes_to_blur = []
 
        else:
            # Odd frames: reuse last decision, never touch fade_counter here
            # FIX: was accidentally keeping stale boxes forever on odd frames
            boxes_to_blur = last_boxes if fade_counter > 0 else []
 
        for (x1, y1, x2, y2, cls_id) in boxes_to_blur:
            frame = blur_region(frame, x1, y1, x2, y2)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
            cv2.putText(frame, f'REDACTED {model.names[cls_id]}',
                       (x1, y1 - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
            print(f'Blurred: {model.names[cls_id]}')
 
        # Show preview window
        cv2.imshow('Sentinet - Privacy Protection', frame)
 
        # Send blurred frame to virtual camera
        frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        vcam.send(frame_rgb)
        vcam.sleep_until_next_frame()
 
        if cv2.waitKey(1) & 0xFF == ord('q'):
            break
 
cap.release()
cv2.destroyAllWindows()
print('Done.')