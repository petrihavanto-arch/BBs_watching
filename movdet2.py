#! /usr/bin/env python3

import cv2
import numpy as np
import time
import requests
import os
from datetime import datetime
from pathlib import Path
from ultralytics import YOLO

import logging

from dotenv import load_dotenv
load_dotenv()

debug_level = os.getenv('DEBUG_LEVEL_MOVDET', 'INFO')


logger = logging.getLogger(__name__)
#logging.basicConfig(filename='movdet.log', encoding='utf-8', level=logging.DEBUG)
logging.basicConfig(encoding='utf-8', level=debug_level,format='%(asctime)s %(funcName)s %(lineno)d %(message)s')

PIC_IP = os.getenv("PIC_SERVER_IP")
PIC_PORT = os.getenv("PIC_SERVER_PORT")
PIC_API_URL = f"http://{PIC_IP}:{PIC_PORT}/api/inventory"
PIC_API_ORIGINAL_URL = f"http://{PIC_IP}:{PIC_PORT}/image/original"

LAMP_S_IP=os.getenv("LAMP_SERVER_IP")
LAMP_S_PORT=os.getenv("LAMP_SERVER_PORT")
LAMP_API_URL_SET = f"http://{LAMP_S_IP}:{LAMP_S_PORT}/set"

RAM_DISK = os.getenv("RAM_DISK")
YOLOMODEL = os.getenv("YOLOMODEL")


# --- Configuration ---
COOLDOWN_SECONDS = 15
MIN_MOTION_AREA = 500  # Adjust based on how large the object should be
SENSITIVITY = 25       # Lower is more sensitive
# ---------------------

avg = None
last_alert_time = 0

print("Monitoring JPEG stream...")

def cleanup_ramdisk(directory_path: str, keep_count: object = 10) -> None:
        # 1. Path object for the directory
        logging.debug(f'Siivotaan: {directory_path}')
        path = Path(directory_path)

        # 2. Get all .jpg and .jpeg files
        # Using rglob if you want subdirectories, or glob for just the folder
        files = list(path.glob('*.jp*g'))

        # 3. Sort files by modification time (newest first)
        # os.path.getmtime returns a timestamp; we sort descending
        files.sort(key=os.path.getmtime, reverse=True)

        # 4. Identify files to delete (everything after index 9)
        to_delete = files[keep_count:]

        # 5. Remove the files
        for file in to_delete:
            try:
                file.unlink()
                print(f"Deleted: {file.name}")
            except Exception as e:
                print(f"Error deleting {file.name}: {e}")

class HaeAsiat:
    def __init__(self, target_items):
        self.target_items = target_items  # List of items to watch (e.g., ['person', 'box'])
        self.model=YOLO(YOLOMODEL)
        logging.info("Starting HaeAsiat")

    def tutki(self, kuva):
        labels=[]
        results = self.model(kuva, verbose=False)[0]
        for result in results:
            for box in result.boxes:
                labels.append(self.model.names[int(box.cls[0])])
        logging.debug(f"Kuvasta löytyi{labels}")
        yhteisia = not set(self.target_items).isdisjoint(labels)
        logging.debug(f"Yhteisiä: {yhteisia}")
        return yhteisia


kuvastahaku = HaeAsiat(['person', 'car'])

while True:
    try:
        # 1. Fetch the JPEG from the API
        response = requests.get(PIC_API_ORIGINAL_URL, timeout=30)
        if response.status_code != 200:
            continue

        # 2. Decode JPEG bytes into OpenCV format
        img_array = np.frombuffer(response.content, dtype=np.uint8)
        frame = cv2.imdecode(img_array, cv2.IMREAD_COLOR)

        if frame is None:
            continue

        # 3. Pre-process (Resize to 500px width to save Pi CPU)
        resized = cv2.resize(frame, (500, int(frame.shape[0] * (500 / frame.shape[1]))))
        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        # 4. Initialize or update the Background Model
        if avg is None:
            avg = gray.copy().astype("float")
            continue

        # Accumulate the weighted average (this handles light shifts)
        # 0.5 is the 'learning rate'; lower values make the background update slower
        cv2.accumulateWeighted(gray, avg, 0.5)
        frame_delta = cv2.absdiff(gray, cv2.convertScaleAbs(avg))

        # 5. Threshold and Contour Detection
        thresh = cv2.threshold(frame_delta, SENSITIVITY, 255, cv2.THRESH_BINARY)[1]
        thresh = cv2.dilate(thresh, None, iterations=2)
        cnts, _ = cv2.findContours(thresh.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # 6. Check for motion
        motion_detected = False
        for c in cnts:
            if cv2.contourArea(c) < MIN_MOTION_AREA:
                continue
            logging.debug("liike havaittu")
            motion_detected = True
            break








        # 7. Cooldown Logic
        curr_time = time.time()
        if motion_detected and (curr_time - last_alert_time > COOLDOWN_SECONDS):
            logging.info(f"Motion Detected! [{time.ctime(curr_time)}]")
            requests.get(LAMP_API_URL_SET, timeout=30)
            savepath = os.path.join(RAM_DISK, f'{datetime.now().strftime("%Y%m%d_%H%M%S")}_downloaded_detection.jpg')
            # Action: e.g., Save the frame that triggered the motion
            cv2.imwrite(savepath, frame)
            cleanup_ramdisk(directory_path=RAM_DISK)
            last_alert_time = curr_time
            if kuvastahaku()

    except Exception as e:
        print(f"Error: {e}")
        time.sleep(5)

    # Polling interval: don't hammer the API more than 2-3 times per second
    time.sleep(0.4)