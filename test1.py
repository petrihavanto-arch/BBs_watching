#! /usr/bin/env python3

import cv2
import numpy as np
import time
import logging
import os
import requests
from datetime import datetime
from BitsNPieces.proccmdline_test import proccmdline
from dotenv import load_dotenv
import sdnotify
n = sdnotify.SystemdNotifier()

load_dotenv()

debug_level = os.getenv('DEBUG_LEVEL_MOVDET', 'DEBUG')

# Configure logging FIRST, before importing/loading YOLO
logging.basicConfig(
    encoding='utf-8',
    level=debug_level,
    format='%(asctime)s %(message)s',
    force=True  # Force reconfiguration even if already configured
)

# NOW import and configure YOLO
from ultralytics import YOLO
logging.getLogger('ultralytics').setLevel(logging.WARNING)
YOLOMODEL = os.getenv("YOLOMODEL","yolo11n.pt")
model = YOLO(YOLOMODEL)

from livecamera import LiveCamera, VideoFileCamera
from cleanup_ramdisk import cleanup_ramdisk

# Create your logger
logger = logging.getLogger(__name__)
logger.setLevel(debug_level)


RAM_DISK = os.getenv("RAM_DISK")

# --- Force FFmpeg Timeouts (CRITICAL for RTSP) ---
# This prevents cv2.VideoCapture from hanging indefinitely on a dead network
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp|timeout;5000000"

# --- Environment & URL Setup ---
USER = os.getenv("TP_USER", "admin")
PASS = os.getenv("TP_PASS", "password")
TP_IP = os.getenv("TP_IP", "password")
RTSP_URL = f"rtsp://{USER}:{PASS}@{TP_IP}:554/stream1"


LAMP_S_IP=os.getenv("LAMP_SERVER_IP")
LAMP_S_PORT=os.getenv("LAMP_SERVER_PORT")
LAMP_API_URL_SET = f"http://{LAMP_S_IP}:{LAMP_S_PORT}/set"


# --- Configuration ---
ROI = (300, 200, 2300, 1400)
TARGET_ITEMS = {"person", "car"}
N_PERSISTENCE = 2
MAX_LIGHT_CHANGE = 0.80
MIN_AREA = 500
COOLDOWN = 30

WATCHDOG_TIMEOUT = 5.0  # Seconds before we declare the stream "frozen"
logger.debug("Alustukst tehty")


def preprocess_for_motion(frame, width=500):
    h, w = frame.shape[:2]
    scale = width / w
    resized = cv2.resize(frame, (width, int(h * scale)))
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (21, 21), 0)
    return gray


def is_center_in_roi(box, roi):
    # YOLO box centers are [cx, cy, w, h]
    cx, cy, _, _ = box.xywh[0].tolist()
    x1, y1, x2, y2 = roi
    return x1 <= cx <= x2 and y1 <= cy <= y2


def run_inference(frame, model, targets, roi):
    results = model(frame, verbose=False)
    match_found = False

    for result in results:
        for box in result.boxes:
            label = model.names[int(box.cls[0])]
            if label in targets and is_center_in_roi(box, roi):
                match_found = True
                break
        if match_found:
            break

    # Always return the first result (even if no matches)
    return match_found, results[0] if results else None


def detect_motion(gray_frame, avg_background):
    # Low alpha (0.02) makes the background update slowly (less aggressive)
    cv2.accumulateWeighted(gray_frame, avg_background, 0.02)
    delta = cv2.absdiff(gray_frame, cv2.convertScaleAbs(avg_background))
    thresh = cv2.threshold(delta, 25, 255, cv2.THRESH_BINARY)[1]
    thresh = cv2.dilate(thresh, None, iterations=2)

    change_percent = np.sum(thresh == 255) / thresh.size
    if change_percent > MAX_LIGHT_CHANGE:
        return False, True
    cnts, _ = cv2.findContours(thresh.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    has_motion = any(cv2.contourArea(c) > MIN_AREA for c in cnts)

    return has_motion, False  #

# --- Main Application ---



def run_security_system(testi, video_file=None):
    global RAM_DISK
    global model

    logger.debug("käynnistyy")
    if video_file is not None:
        cam = VideoFileCamera(video_file)
        logger.info("Video input: %s (loops at end)", video_file)
    else:
        cam = LiveCamera(RTSP_URL)
        logger.info("Camera input: %s", RTSP_URL)

    avg_bg = None
    motion_counter = 0
    last_alert_time = 0

    logger.info("Security System Active.")

    try:
        while True:
            full_frame = cam.get_frame()
            if full_frame is None:
                logger.debug("Full_frame = None!")
                time.sleep(0.1)
                continue
            else:
                n.notify("WATCHDOG=1")

            # 1. Motion Detection
            gray = preprocess_for_motion(full_frame)
            if avg_bg is None:
                avg_bg = gray.copy().astype("float")
                continue

            has_motion, massive_change = detect_motion(gray, avg_bg)

            # 2. Filter Logic
            if massive_change:
                logger.info("Light change/Global movement filtered.")
                motion_counter = 0
                continue

            if has_motion:
                motion_counter += 1
                logger.info(f"Motion persisting: {motion_counter}")

            else:
                motion_counter = 0

            # 3. YOLO Validation
            if motion_counter >= N_PERSISTENCE:
                now = time.time()
                if (now - last_alert_time) > COOLDOWN:
                    match_found, yolo_result = run_inference(full_frame, model, TARGET_ITEMS, ROI)
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    if yolo_result:
                        if match_found:
                            logger.debug("Löytyi")
                            savepath = os.path.join(RAM_DISK, f'{timestamp}_detection_hit.jpg')
                        else:
                            logger.debug("Ei löytynyt")
                            savepath = os.path.join(RAM_DISK, f'{timestamp}_detection_nohit.jpg')
                        cv2.imwrite(savepath, yolo_result.plot())
                        cleanup_ramdisk(RAM_DISK)

                    if match_found:
                        logger.info("🎯 TARGET DETECTED IN ROI!")
                        try:
                            if not testi:
                                requests.get(LAMP_API_URL_SET, timeout=30)
                        except requests.exceptions.Timeout:
                            logger.info("LAMP_API_URL_ADD timed out")
                        except requests.exceptions.RequestException as e:
                            logger.error(f"Lamp Request Failed: {e}")

                        last_alert_time = now
                    else:
                        logger.info("Motion detected but no target match")

                    # Reset counter after an inference check to avoid double-triggers
                    motion_counter = 0


            time.sleep(0.1)


    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        cam.stop()


if __name__ == "__main__":
    logger.debug("Main alkaa")
    args = proccmdline()
    testitila = bool(args.testi or args.file)
    if testitila:
        logger.info("Testitila päällä - ei lampunohjausta")
    else:
        logger.info("Normaali ajo - lampunhjaus käytössä")
    run_security_system(testitila, video_file=args.file)