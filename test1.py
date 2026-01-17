import cv2
import numpy as np
import time
import logging
import os
import requests
from datetime import datetime
from pathlib import Path
from ultralytics import YOLO
from livecamera import LiveCamera

from dotenv import load_dotenv

load_dotenv()

debug_level = os.getenv('DEBUG_LEVEL_MOVDET', 'INFO')

logging.basicConfig(level=debug_level, format='%(levelname)s: %(message)s')
logger = logging.getLogger(__name__)


RAM_DISK = os.getenv("RAM_DISK")
debug_level = os.getenv("DEBUG_LEVEL")

YOLOMODEL = os.getenv("YOLOMODEL")

RAM_DISK = os.getenv("RAM_DISK")

# --- Force FFmpeg Timeouts (CRITICAL for RTSP) ---
# This prevents cv2.VideoCapture from hanging indefinitely on a dead network
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;udp|timeout;5000000"

# --- Environment & URL Setup ---
USER = os.getenv("TP_USER", "admin")
PASS = os.getenv("TP_PASS", "password")
TP_IP = os.getenv("TP_IP", "password")
RTSP_URL = f"rtsp://{USER}:{PASS}@{TP_IP}:554/stream1"


LAMP_S_IP=os.getenv("LAMP_SERVER_IP")
LAMP_S_PORT=os.getenv("LAMP_SERVER_PORT")
LAMP_API_URL_SET = f"http://{LAMP_S_IP}:{LAMP_S_PORT}/set"


# --- Configuration ---
ROI = (400, 300, 1500, 900)
TARGET_ITEMS = {"person", "car"}
N_PERSISTENCE = 5
MAX_LIGHT_CHANGE = 0.80
MIN_AREA = 500
COOLDOWN = 30

WATCHDOG_TIMEOUT = 5.0  # Seconds before we declare the stream "frozen"


def preprocess_for_motion(frame, width=500):
    h, w = frame.shape[:2]
    scale = width / w
    resized = cv2.resize(frame, (width, int(h * scale)))
    gray = cv2.cvtColor(resized, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (21, 21), 0)
    return gray


def detect_motion(gray_frame, avg_background):
    cv2.accumulateWeighted(gray_frame, avg_background, 0.5)
    delta = cv2.absdiff(gray_frame, cv2.convertScaleAbs(avg_background))
    thresh = cv2.threshold(delta, 25, 255, cv2.THRESH_BINARY)[1]
    thresh = cv2.dilate(thresh, None, iterations=2)

    change_percent = np.sum(thresh == 255) / thresh.size
    if change_percent > MAX_LIGHT_CHANGE:
        return False, True

    cnts, _ = cv2.findContours(thresh.copy(), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    has_motion = any(cv2.contourArea(c) > MIN_AREA for c in cnts)

    return has_motion, False


def is_center_in_roi(box, roi):
    # YOLO box centers are [cx, cy, w, h]
    cx, cy, _, _ = box.xywh[0].tolist()
    x1, y1, x2, y2 = roi
    return x1 <= cx <= x2 and y1 <= cy <= y2


def run_inference(frame, model, targets, roi):
    results = model(frame, verbose=False)
    for result in results:
        for box in result.boxes:
            label = model.names[int(box.cls[0])]
            if label in targets and is_center_in_roi(box, roi):
                return True, result
    return False, None

def cleanup_ramdisk(self, directory_path: str, keep_count: object = 10) -> None:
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

# --- Main Application ---

def run_security_system():
    cam = LiveCamera(RTSP_URL)
    model = YOLO("yolo11n.pt")

    avg_bg = None
    motion_counter = 0
    last_alert_time = 0

    logger.info("Security System Active.")

    try:
        while True:
            full_frame = cam.get_frame()
            if full_frame is None:
                time.sleep(0.1)
                continue

            # 1. Motion Detection
            gray = preprocess_for_motion(full_frame)
            if avg_bg is None:
                avg_bg = gray.copy().astype("float")
                continue

            has_motion, massive_change = detect_motion(gray, avg_bg)

            # 2. Filter Logic
            if massive_change:
                logging.info("Light change/Global movement filtered.")
                motion_counter = 0
                continue

            if has_motion:
                motion_counter += 1
                logging.info(f"Motion persisting: {motion_counter}")

            else:
                motion_counter = 0

            # 3. YOLO Validation
            if motion_counter >= N_PERSISTENCE:
                now = time.time()
                if (now - last_alert_time) > COOLDOWN:
                    match_found, yolo_result = run_inference(full_frame, model, TARGET_ITEMS, ROI)

                    if match_found:
                        logger.info("🎯 TARGET DETECTED IN ROI!")
                        filename = f"alert_{int(now)}.jpg"
                        savepath = os.path.join(RAM_DISK, f'{datetime.now().strftime("%Y%m%d_%H%M%S")}_detection.jpg')
                        cv2.imwrite(filename, yolo_result.plot())
                        try:
                            requests.get(LAMP_API_URL_SET, timeout=30)
                        except requests.exceptions.Timeout:
                            logging.info(f"LAMP_API_URL_ADD timed out")
                        last_alert_time = now

                    motion_counter = 0

            time.sleep(0.05)

    except KeyboardInterrupt:
        logger.info("Shutting down...")
    finally:
        cam.stop()


if __name__ == "__main__":
    run_security_system()