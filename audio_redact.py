import speech_recognition as sr
import re
import threading
import queue
import time

# Sensitive patterns to detect in speech
SENSITIVE_PATTERNS = [
    (r"password", "PASSWORD DETECTED"),
    (r"\b\d{4}[\s]?\d{4}[\s]?\d{4}\b", "AADHAAR DETECTED"),
    (r"\b\d{4}[\s]?\d{4}[\s]?\d{4}[\s]?\d{4}\b", "CARD NUMBER DETECTED"),
    (r"\b[6-9]\d{9}\b", "PHONE NUMBER DETECTED"),
    (r"\b\d{6,8}\b", "OTP DETECTED"),
    (r"\b[A-Z]{5}\d{4}[A-Z]\b", "PAN CARD DETECTED"),
]

recognizer = sr.Recognizer()
audio_queue = queue.Queue()

def check_sensitive(text):
    """Check if text contains sensitive information"""
    text_upper = text.upper()
    for pattern, label in SENSITIVE_PATTERNS:
        if re.search(pattern, text_upper, re.IGNORECASE):
            return label
    return None

def listen_continuously():
    """Continuously listen to microphone"""
    with sr.Microphone() as source:
        print("Calibrating microphone...")
        recognizer.adjust_for_ambient_noise(source, duration=1)
        print("Sentinet Audio Protection ACTIVE!")
        print("Listening for sensitive speech...")
        print("Press Ctrl+C to stop")
        print("-" * 40)

        while True:
            try:
                audio = recognizer.listen(source, timeout=3, phrase_time_limit=5)
                audio_queue.put(audio)
            except sr.WaitTimeoutError:
                pass
            except Exception as e:
                print(f"Mic error: {e}")

def process_audio():
    """Process audio chunks and detect sensitive speech"""
    while True:
        try:
            audio = audio_queue.get(timeout=1)
            text = recognizer.recognize_google(audio)
            print(f"Heard: {text}")

            # Check for sensitive content
            result = check_sensitive(text)
            if result:
                print(f"🚨 ALERT: {result} — Audio would be BLEEPED!")
                print(f"   Detected in: '{text}'")
                print("-" * 40)
            else:
                print(f"✅ Safe speech")

        except queue.Empty:
            pass
        except sr.UnknownValueError:
            pass
        except Exception as e:
            print(f"Processing error: {e}")

# Start both threads
listener = threading.Thread(target=listen_continuously, daemon=True)
processor = threading.Thread(target=process_audio, daemon=True)

listener.start()
processor.start()

try:
    while True:
        time.sleep(0.1)
except KeyboardInterrupt:
    print("\nSentinet Audio stopped.")
