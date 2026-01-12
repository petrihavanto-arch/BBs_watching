#! /usr/bin/env python3

import time
import requests
import math
import os
from pathlib import Path

from suntime import Sun
from zoneinfo import ZoneInfo
from datetime import datetime, timedelta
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
PIC_API_ANNOTATED_URL = f"http://{PIC_IP}:{PIC_PORT}/image/annotated"


LAMP_S_IP=os.getenv("LAMP_SERVER_IP")
LAMP_S_PORT=os.getenv("LAMP_SERVER_PORT")
LAMP_API_URL_ADD = f"http://{LAMP_S_IP}:{LAMP_S_PORT}/add"
LAMP_API_URL_OFF = f"http://{LAMP_S_IP}:{LAMP_S_PORT}/off"

RAM_DISK = os.getenv("RAM_DISK")

sleeptime = float(os.getenv("SLEEP_TIME"))

MOVE_THRESHOLD = 25       # Sensitivity: lower is more sensitive

valo_paalla = False

class MovementMonitor:
    def __init__(self, target_items, timeout_minutes):
        self.prev_entities = []
        self.target_items = target_items  # List of items to watch (e.g., ['person', 'box'])
        self.timeout_seconds = timeout_minutes * 60
        self.last_move_time = time.time()  # Initialize with current time
        logging.info("Starting")
        logging.info(f"Pic API:{PIC_API_URL}")

    def _cleanup_ramdisk(self, directory_path: str, keep_count: object = 10) -> None:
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


    def _tallenna_havaittu(self):
        global RAM_DISK

        savepath = os.path.join(RAM_DISK, f'{datetime.now().strftime("%Y%m%d_%H%M%S")}_downloaded_detection.jpg')
        logging.debug(f'Savepath: {savepath}')
        response = requests.get(PIC_API_ANNOTATED_URL, timeout=30)
        if response.headers.get('Content-Type') == 'image/jpeg':
            with open(savepath, "wb") as f:
                f.write(response.content)
        self._cleanup_ramdisk(RAM_DISK)

    def calculate_distance(self, p1, p2):
        return math.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

    def get_remaining_time(self):
        """Calculates how many seconds are left until the 10min timer hits zero."""
        elapsed = time.time() - self.last_move_time
        remt = max(0, self.timeout_seconds - elapsed)
        return remt

    def check_movement(self):
        global valo_paalla
        try:
            response = requests.get(PIC_API_URL, timeout=5)
            data = response.json()
            current_entities = data.get('entities', [])
            logging.debug(current_entities)

            movement_occurred = False

            for i, current in enumerate(current_entities):
                # Only check items in our target list
                if current['label'] in self.target_items:
                    if i < len(self.prev_entities):
                        prev = self.prev_entities[i]

                        if current['label'] == prev['label']:
                            dist = self.calculate_distance(current['center'], prev['center'])

                            if dist > MOVE_THRESHOLD:
                                # MOVEMENT DETECTED
                                movement_occurred = True
                                self.last_move_time = time.time() # RESET TIMER
                                logging.info(f"-> Detected movement of {current['label']}! Timer reset.")
                                if not valo_paalla:
                                    self._tallenna_havaittu()
                                    valo_paalla = True
                                    if is_nighttime():
                                        try:
                                            requests.get(LAMP_API_URL_ADD, timeout=30)
                                        except requests.exceptions.Timeout:
                                             logging.info(f"LAMP_API_URL_ADD timed out")


            self.prev_entities = current_entities
            return movement_occurred, data.get('counts', {})

        except Exception as e:
            logging.debug(f'error: {str(e)}')
            return False, {"error": str(e)}


def is_nighttime(lat=60.20, lon=24.65):
    """Returns True if the current local time is between sunset and sunrise."""
    sun = Sun(lat, lon)

    # Get today's sunrise and sunset in UTC
    # Note: suntime handles the solar math; we compare in UTC to avoid timezone headaches
def is_nighttime(lat=60.20, lon=24.65):
    """Returns True if the current time is between sunset+1h and sunrise-1h."""
    sun = Sun(lat, lon)

    try:
        # suntime returns UTC-aware datetime objects
        today_sr = sun.get_sunrise_time()
        today_ss = sun.get_sunset_time()

        # Get current time as UTC-aware to match the library
        now_utc = datetime.now(ZoneInfo("UTC"))

        # Define the threshold (Sunset + 1h until Sunrise - 1h)
        night_start = today_ss + timedelta(hours=1)
        night_end = today_sr - timedelta(hours=1)

        # Logic: It is night if we are PAST tonight's sunset OR BEFORE today's sunrise
        if now_utc > night_start or now_utc < night_end:
            logging.debug(f"NIGHT: Now({now_utc}) is outside {night_end} and {night_start}")
            return True

        logging.debug(f"DAY: Now({now_utc}) is between {night_end} and {night_start}")
        return False

    except ValueError:
        # Handles Polar Day/Night if you ever take the setup to Lapland
        return False
# --- EXECUTION ---

# Parameters: Watch for people and boxes, reset timer to 10 minutes
monitor = MovementMonitor(target_items=['person', 'dog', 'cat', 'car'], timeout_minutes=5)

logging.info(f"Monitoring for: {monitor.target_items}")
while True:
    moved, counts = monitor.check_movement()

    remaining = monitor.get_remaining_time()
    mins, secs = divmod(int(remaining), 60)

    if remaining > 0:
        logging.debug(f"[{mins:02d}:{secs:02d}] Status: OK | Items: {counts}")  #, end="\r"
    else:
        if valo_paalla:
            logging.debug(f"---------[00:00] ALERT: No movement detected----------")
            try:
                requests.get(LAMP_API_URL_OFF, timeout=30)
            except requests.exceptions.Timeout:
                logging.info(f"LAMP_API_URL_OFF timed out")
            logging.info("Valo pois")
            valo_paalla = False


    time.sleep(sleeptime)
