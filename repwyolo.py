import cv2
import os
from ultralytics import YOLO
from collections import Counter

from time import sleep
from dotenv import load_dotenv
load_dotenv()

# 2. Configuration (Use the 'Camera Account' username/password, NOT your email)
USER = os.getenv("TP_USER")
PASS = os.getenv("TP_PASS")
IP = "192.168.100.158"

# 1. SETUP: Fix the stream timeout and load YOLO
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
model = YOLO("yolo11n.pt")  # or "yolov8n.pt" if you prefer
IMAGE_PATH = "/mnt/ramdisk/snapshot.jpg"

URL = f"rtsp://{USER}:{PASS}@{IP}:554/stream1"

def process_inventory():
    cap = cv2.VideoCapture(URL)
    while True:
        ret, frame = cap.read()

        if not ret:
            print("Failed to grab frame. Check camera account or network.")
            return

        # 3. RUN YOLO INFERENCE
        results = model(frame)[0]

        # 4. PRINT INVENTORY
        # Get all detected class names
        detections = [results.names[int(c)] for c in results.boxes.cls]
        inventory = Counter(detections)

        print("\n--- Current Inventory ---")
        if not inventory:
            print("No objects detected.")
        for item, count in inventory.items():
            print(f"{item.capitalize()}: {count}")
        print("-------------------------\n")

        # 5. SAVE ANNOTATED IMAGE
        annotated_frame = results.plot() # Draws bounding boxes and labels
        cv2.imwrite(IMAGE_PATH, annotated_frame)
        print("Annotated image saved as 'inventory_result.jpg'")
        sleep(1)
    cap.release()

if __name__ == "__main__":
    process_inventory()