from ultralytics import YOLO

print("Loading model...")
model = YOLO("runs/detect/sentinet_v111/weights/best.pt")

print("Exporting to TensorRT with FP16...")
print("This will take 5-10 minutes the first time!")
print("Don't close the terminal!")

model.export(
    format="engine",
    device=0,
    half=True,
    imgsz=640,
    workspace=2,
)

print("=" * 45)
print("Done! Optimized model saved!")
print("Location: runs/detect/sentinet_v111/weights/best.engine")
print("=" * 45)
