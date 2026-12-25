import cv2
import os
from dotenv import load_dotenv

# 1. FIX THE TIMEOUT: Force OpenCV to use TCP (prevents packet loss on Wi-Fi)
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
load_dotenv()

# 2. Configuration (Use the 'Camera Account' username/password, NOT your email)
USER = os.getenv("TP_USER")
PASS = os.getenv("TP_PASS")
IP = "192.168.100.151"

# Use stream2 (720p) if stream1 (2K/4K) is too slow or timing out
URL = f"rtsp://{USER}:{PASS}@{IP}:554/stream1"

def take_snapshot():
    cap = cv2.VideoCapture(URL)

    # Wait a moment for the buffer to fill
    if not cap.isOpened():
        print("Error: Could not open stream. Double-check IP and Camera Account.")
        return

    # Read one frame
    while True:
        ret, frame = cap.read()

        if ret:
            cv2.imwrite("../tapo_snapshot.jpg", frame)
            print("Snapshot saved as tapo_snapshot.jpg")
        else:
            print("Error: Failed to grab frame from stream.")

    cap.release()

if __name__ == "__main__":
    take_snapshot()
