import cv2
from ultralytics import YOLO

# Load the YOLO model
model = YOLO('yolov8n.pt')
model.to('cuda')

# Check if GPU or CPU is being used
print('Using device:', model.device)

# Open your webcam
cap = cv2.VideoCapture(0)

if not cap.isOpened():
    print("ERROR: Cannot open webcam!")
else:
    print("Webcam opened! Window should appear...")

while cap.isOpened():
    ret, frame = cap.read()
    if not ret:
        print("Failed to grab frame")
        break

    # Run YOLO detection on the frame
    results = model(frame, verbose=False)

    # Draw detection boxes on the frame
    annotated_frame = results[0].plot()

    # Show the frame in a popup window
    cv2.imshow('Sentinet - Live Detection', annotated_frame)

    # Press Q to quit
    if cv2.waitKey(1) & 0xFF == ord('q'):
        break

cap.release()
cv2.destroyAllWindows()
print("Done.")
