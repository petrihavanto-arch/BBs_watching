#! /usr/bin/env python3


import cv2
import numpy as np
import time
import threading
import logging
from ultralytics import YOLO

import requests
import os
from dotenv import load_dotenv
load_dotenv()

# --- Configuration & Numerical Debug Levels ---

USER = os.getenv("TP_USER")
PASS = os.getenv("TP_PASS")
IP = "192.168.100.151"
RTSP_URL = f"rtsp://{USER}:{PASS}@{IP}:554/stream1"

LAMP_S_IP=os.getenv("LAMP_SERVER_IP")
LAMP_S_PORT=os.getenv("LAMP_SERVER_PORT")
LAMP_API_URL_SET = f"http://{LAMP_S_IP}:{LAMP_S_PORT}/set"

SLEEP_TIME = 2
VERBOSE_LEVEL = 15  # Between INFO (20) and DEBUG (10)
TARGET_ITEMS = {"person", "car", "bicycle"}
N_PERSISTENCE = 2        # Motion must last this many frames
MAX_LIGHT_CHANGE = 0.80  # Ignore if >80% of frame changes
MIN_AREA = 500           # Minimum pixel size of motion
COOLDOWN = 30            # Seconds between YOLO alerts

logging.addLevelName(VERBOSE_LEVEL, "VERBOSE")
logging.basicConfig(level=VERBOSE_LEVEL, format='%(levelname)s - %(asctime)s - %(funcName)s - %(lineno)d - %(message)s')
logger = logging.getLogger(__name__)

class LiveCamera:
    def __init__(self, url):
        self.cap = cv2.VideoCapture(url)
        self.latest_frame = None
        self.stopped = False
        threading.Thread(target=self._update, daemon=True).start()

    def _update(self):
        while not self.stopped:
            if not self.cap.grab():
                logger.warning("Lost stream. Reconnecting...")
                self.cap.open(RTSP_URL)
                time.sleep(SLEEP_TIME)
                continue
            success, frame = self.cap.retrieve()
            if success:
                self.latest_frame = frame
                cv2.imwrite("/mnt/ramdisk/snapshot.jpg", frame)

    def get_frame(self):
        return self.latest_frame

# --- Logic Implementation ---

def run_detector():
    cam = LiveCamera(RTSP_URL)
    model = YOLO("yolo11n.pt")

    avg = None
    motion_counter = 0
    last_alert_time = 0

    logger.info("System Initialized. Monitoring for persistent motion...")

    while True:
        frame = cam.get_frame()
        if frame is None:
            time.sleep(0.1)
            continue

        # 1. Pre-process (Low res for Pi performance)
        resized = cv2.resize(frame, (500, 375))
        gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
        gray = cv2.GaussianBlur(gray, (21, 21), 0)

        if avg is None:
            avg = gray.copy().astype("float")
            continue

        # 2. Update Background & Get Delta
        cv2.accumulateWeighted(gray, avg, 0.5)
        frame_delta = cv2.absdiff(gray, cv2.convertScaleAbs(avg))
        thresh = cv2.threshold(frame_delta, 25, 255, cv2.THRESH_BINARY)[1]
        thresh = cv2.dilate(thresh, None, iterations=2)

        # 3. Analyze Change Magnitude (Light Switch Filter)
        white_pixels = np.sum(thresh == 255)
        total_pixels = thresh.shape[0] * thresh.shape[1]
        change_percent = white_pixels / total_pixels

        if change_percent > MAX_LIGHT_CHANGE:
            logger.log(VERBOSE_LEVEL, f"Light switch detected ({change_percent:.2%}). Resetting counter.")
            motion_counter = 0
            continue

        # 4. Check for Motion "Blobs"
        cnts, _ = cv2.findContours(thresh.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        has_motion = any(cv2.contourArea(c) > MIN_AREA for c in cnts)

        # 5. Persistence Logic
        if has_motion:
            motion_counter += 1
            logger.log(VERBOSE_LEVEL, f"Motion persisting: {motion_counter}/{N_PERSISTENCE}")
        else:
            motion_counter = 0 # Reset immediately if motion stops

        # 6. Trigger YOLO
        if motion_counter >= N_PERSISTENCE:
            current_time = time.time()
            if (current_time - last_alert_time) > COOLDOWN:
                logger.info("Persistence threshold met. Analyzing with YOLO...")

                results = model(frame, verbose=False)
                cv2.imwrite("/mnt/ramdisk/1.jpg", results[0].plot())

                # Use Set logic for clean list comparison
                detected = {model.names[int(box.cls[0])] for r in results for box in r.boxes}

                if not detected.isdisjoint(TARGET_ITEMS):
                    logger.info(f"MATCH FOUND: {detected & TARGET_ITEMS}")
                    #requests.get(LAMP_API_URL_SET, timeout=30)
                    # You can return True here or trigger an external action
                    last_alert_time = current_time
                else:
                    logger.log(VERBOSE_LEVEL, f"Objects detected ({detected}), but none match targets.")

                motion_counter = 0 # Reset after analysis

        time.sleep(0.05) # Yield to thread

if __name__ == "__main__":
    run_detector()