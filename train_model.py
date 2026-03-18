import multiprocessing
from ultralytics import YOLO

if __name__ == '__main__':
    multiprocessing.freeze_support()
    
    model = YOLO('yolov8n.pt')

    model.train(
        data='datasets/id_card_augmented/data.yaml',
        epochs=75,
        imgsz=640,
        device='cuda',
        batch=8,
        name='sentinet_augmented',
        patience=20,
        workers=0,
        split='train'
    )

    print('Training complete!')
    print('Model saved to: runs/detect/sentinet_augmented/weights/best.pt')
