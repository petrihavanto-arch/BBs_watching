import requests
import time
import math
import os

from dotenv import load_dotenv
load_dotenv()

PI_IP = os.getenv("PIC_SERVER_IP")
PORT = os.getenv("PIC_SERVER_PORT")

# --- CONFIG ---
PI_IP = "192.168.100.136"  # Replace with your Pi's IP
API_URL = f"http://{PI_IP}:{PORT}/api/inventory"

MOVE_THRESHOLD = 25        # Sensitivity: lower is more sensitive




class MovementMonitor:
    def __init__(self, target_items, timeout_minutes):
        self.prev_entities = []
        self.target_items = target_items  # List of items to watch (e.g., ['person', 'box'])
        self.timeout_seconds = timeout_minutes * 60
        self.last_move_time = time.time()  # Initialize with current time

    def calculate_distance(self, p1, p2):
        return math.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

    def get_remaining_time(self):
        """Calculates how many seconds are left until the 10min timer hits zero."""
        elapsed = time.time() - self.last_move_time
        remaining = max(0, self.timeout_seconds - elapsed)
        return remaining

    def check_movement(self):
        try:
            response = requests.get(API_URL, timeout=5)
            data = response.json()
            current_entities = data.get('entities', [])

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
                                print(f"-> Detected movement of {current['label']}! Timer reset.")

            self.prev_entities = current_entities
            return movement_occurred, data.get('counts', {})

        except Exception as e:
            return False, {"error": str(e)}

# --- EXECUTION ---

# Parameters: Watch for people and boxes, reset timer to 10 minutes
monitor = MovementMonitor(target_items=['person', 'dog', 'cat', 'car'], timeout_minutes=10)

print(f"Monitoring for: {monitor.target_items}")

while True:
    moved, counts = monitor.check_movement()

    remaining = monitor.get_remaining_time()
    mins, secs = divmod(int(remaining), 60)

    if remaining > 0:
        print(f"[{mins:02d}:{secs:02d}] Status: OK | Items: {counts}")  #, end="\r"
    else:
        print(f"[00:00] ALERT: No movement detected for 10 minutes!          ")

    time.sleep(2)