from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn
import threading
import cv2
from ultralytics import YOLO
import datetime
import speech_recognition as sr
import re
import queue
 
# ── APP SETUP ──────────────────────────────────────────────────────
 
app = FastAPI(title="Sentinet API", version="1.0.0")
 
app.add_middleware(CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"])
 
# ── GLOBAL STATE ───────────────────────────────────────────────────
 
state = {
    "video_running": False,
    "audio_running": False,
    "detections": [],
    "audio_alerts": [],
    "confidence_threshold": 0.35
}
 
# Shared audio queue between listener and processor threads
audio_queue = queue.Queue()
 
# ── LOAD YOLO MODEL ────────────────────────────────────────────────
 
model = YOLO("runs/detect/sentinet_v111/weights/best.engine")
 
# ── SENSITIVE SPEECH PATTERNS ──────────────────────────────────────
 
SENSITIVE_PATTERNS = [
    (r"password",                              "PASSWORD DETECTED"),
    (r"\b\d{4}[\s]?\d{4}[\s]?\d{4}\b",        "AADHAAR DETECTED"),
    (r"\b\d{4}[\s]?\d{4}[\s]?\d{4}[\s]?\d{4}\b", "CARD NUMBER DETECTED"),
    (r"\b[6-9]\d{9}\b",                        "PHONE NUMBER DETECTED"),
    (r"\b\d{6,8}\b",                           "OTP DETECTED"),
    (r"\b[A-Z]{5}\d{4}[A-Z]\b",               "PAN CARD DETECTED"),
]
 
def check_sensitive(text):
    text_upper = text.upper()
    for pattern, label in SENSITIVE_PATTERNS:
        if re.search(pattern, text_upper, re.IGNORECASE):
            return label
    return None
 
# ── ENDPOINTS ──────────────────────────────────────────────────────
 
@app.get("/health")
def health_check():
    return {"status": "Sentinet is running", "version": "1.0.0"}
 
@app.get("/status")
def get_status():
    return {
        "video_running": state["video_running"],
        "audio_running": state["audio_running"],
        "total_detections": len(state["detections"]),
        "confidence_threshold": state["confidence_threshold"]
    }
 
@app.post("/start/video")
def start_video():
    if state["video_running"]:
        return {"message": "Video protection already running"}
    state["video_running"] = True
    thread = threading.Thread(target=run_video, daemon=True)
    thread.start()
    return {"message": "Video protection started"}
 
@app.post("/stop/video")
def stop_video():
    state["video_running"] = False
    return {"message": "Video protection stopped"}
 
@app.post("/start/audio")
def start_audio():
    # FIX: Actually start audio threads instead of just setting a flag
    if state["audio_running"]:
        return {"message": "Audio protection already running"}
    state["audio_running"] = True
    threading.Thread(target=run_audio_listener, daemon=True).start()
    threading.Thread(target=run_audio_processor, daemon=True).start()
    return {"message": "Audio protection started"}
 
@app.post("/stop/audio")
def stop_audio():
    # FIX: Setting flag to False will cause threads to exit their while loops
    state["audio_running"] = False
    return {"message": "Audio protection stopped"}
 
@app.get("/detections")
def get_detections():
    return {"detections": state["detections"][-20:]}
 
@app.get("/audio_alerts")
def get_audio_alerts():
    return {"alerts": state["audio_alerts"][-20:]}
 
@app.post("/settings")
def update_settings(confidence: float = 0.35):
    state["confidence_threshold"] = confidence
    return {"message": f"Confidence updated to {confidence}"}
 
# ── VIDEO LOOP ─────────────────────────────────────────────────────
 
def blur_region(frame, x1, y1, x2, y2):
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(frame.shape[1], x2), min(frame.shape[0], y2)
    if x2 <= x1 or y2 <= y1:
        return frame
    region = frame[y1:y2, x1:x2]
    frame[y1:y2, x1:x2] = cv2.GaussianBlur(region, (51, 51), 0)
    return frame
 
def run_video():
    cap = cv2.VideoCapture(0)
    last_boxes = []
    fade_counter = 0
 
    while state["video_running"] and cap.isOpened():
        ret, frame = cap.read()
        if not ret:
            break
 
        results = model(frame, verbose=False, device=0)
        current_boxes = []
 
        for result in results:
            for box in result.boxes:
                cls_id = int(box.cls[0])
                conf   = float(box.conf[0])
                if conf > state["confidence_threshold"]:
                    x1, y1, x2, y2 = map(int, box.xyxy[0])
                    fh, fw = frame.shape[:2]
                    if (x2 - x1) < fw * 0.5 and (y2 - y1) < fh * 0.5:
                        current_boxes.append((x1, y1, x2, y2, cls_id))
                        state["detections"].append({
                            "class":      model.names[cls_id],
                            "confidence": round(conf, 2),
                            "time":       datetime.datetime.now().strftime("%H:%M:%S")
                        })
 
        # FIX: Trim detections list so it never grows forever
        if len(state["detections"]) > 500:
            state["detections"] = state["detections"][-500:]
 
        if current_boxes:
            last_boxes    = current_boxes
            fade_counter  = 8
 
        if not current_boxes and fade_counter > 0:
            fade_counter -= 1
 
        boxes_to_blur = current_boxes if current_boxes else (last_boxes if fade_counter > 0 else [])
 
        for (x1, y1, x2, y2, cls_id) in boxes_to_blur:
            frame = blur_region(frame, x1, y1, x2, y2)
            cv2.rectangle(frame, (x1, y1), (x2, y2), (0, 0, 255), 2)
            cv2.putText(frame, f"REDACTED {model.names[cls_id]}",
                (x1, y1 - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 0, 255), 2)
 
        cv2.imshow("Sentinet - Privacy Protection", frame)
        if cv2.waitKey(1) & 0xFF == ord("q"):
            state["video_running"] = False
            break
 
    cap.release()
    cv2.destroyAllWindows()
 
# ── AUDIO LOOP ─────────────────────────────────────────────────────
 
def run_audio_listener():
    """Continuously capture microphone audio and push to queue."""
    recognizer = sr.Recognizer()
    try:
        with sr.Microphone() as source:
            recognizer.adjust_for_ambient_noise(source, duration=1)
            print("Sentinet Audio: microphone ready.")
            # FIX: Check state["audio_running"] to allow clean stop
            while state["audio_running"]:
                try:
                    audio = recognizer.listen(source, timeout=3, phrase_time_limit=5)
                    audio_queue.put(audio)
                except sr.WaitTimeoutError:
                    pass
                except Exception as e:
                    print(f"Mic error: {e}")
    except Exception as e:
        print(f"Audio listener failed to start: {e}")
        state["audio_running"] = False
 
def run_audio_processor():
    """Process audio from queue and detect sensitive speech."""
    recognizer = sr.Recognizer()
    # FIX: Check state["audio_running"] to allow clean stop
    while state["audio_running"]:
        try:
            audio = audio_queue.get(timeout=1)
            text  = recognizer.recognize_google(audio)
            print(f"[Audio] Heard: {text}")
 
            alert = check_sensitive(text)
            if alert:
                print(f"[Audio] 🚨 ALERT: {alert}")
                state["audio_alerts"].append({
                    "alert": alert,
                    "text":  text,
                    "time":  datetime.datetime.now().strftime("%H:%M:%S")
                })
                # FIX: Trim audio alerts list so it never grows forever
                if len(state["audio_alerts"]) > 200:
                    state["audio_alerts"] = state["audio_alerts"][-200:]
 
        except queue.Empty:
            pass
        except sr.UnknownValueError:
            pass
        except Exception as e:
            print(f"Audio processing error: {e}")
 
# ── START SERVER ───────────────────────────────────────────────────
 
if __name__ == "__main__":
    print("Starting Sentinet API server...")
    print("API docs at: http://localhost:8000/docs")
    uvicorn.run(app, host="0.0.0.0", port=8000)
 