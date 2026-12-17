#! /usr/bin/env python3

import cv2
import os
import time
import threading
import logging


from flask import Flask, send_file, jsonify, render_template, request
from ultralytics import YOLO
from collections import Counter
from dotenv import load_dotenv
load_dotenv()

debug_level = os.getenv('DEBUG_LEVEL_WEB_INV', "INFO")

logger = logging.getLogger(__name__)
#logging.basicConfig(filename='movdet.log', encoding='utf-8', level=logging.DEBUG)
logging.basicConfig(encoding='utf-8', level=debug_level,format='%(asctime)s %(message)s')



USER = os.getenv("TP_USER")
PASS = os.getenv("TP_PASS")
YOLOMODEL = os.getenv("YOLOMODEL")
IP = "192.168.100.151"
RTSP_URL = f"rtsp://{USER}:{PASS}@{IP}:554/stream1"

# --- CONFIGURATION ---
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
RAM_DISK = "/mnt/ramdisk"
ORIGINAL_IMG = os.path.join(RAM_DISK, "original.jpg")
ORIGINAL_IMG_NEW = ORIGINAL_IMG+".new.jpg"

ANNOTATED_IMG = os.path.join(RAM_DISK, "annotated.jpg")
ANNOTATED_IMG_NEW = ANNOTATED_IMG+".new.jpg"

sleeptime = float(os.getenv("SLEEP_TIME"))

class LiveCamera:
    def __init__(self, url):
        self.cap = cv2.VideoCapture(url)
        self.latest_frame = None
        self.stopped = False
        threading.Thread(target=self._update, daemon=True).start()

    def _update(self):
        while not self.stopped:
            if not self.cap.grab():
                self.cap.open(RTSP_URL)
                time.sleep(sleeptime)
                continue
            success, frame = self.cap.retrieve()
            if success:
                self.latest_frame = frame

    def get_frame(self):
        return self.latest_frame

# Initialize
cam = LiveCamera(RTSP_URL)
model = YOLO(YOLOMODEL)
inventory_data = {}
app = Flask(__name__)
log = logging.getLogger('werkzeug')
log.setLevel(logging.ERROR)



def processing_worker():
    global inventory_data
    while True:
        logging.debug("Alkaa")
        frame = cam.get_frame()
        logging.debug("Kuva haettu")
        if frame is not None:
            results = model(frame, verbose=False)[0]
            logging.debug("Kuva prosessoitu")

            # Create a list of detections with coordinates
            current_detections = []
            for box in results.boxes:
                # Get coordinates [x1, y1, x2, y2]
                coords = box.xyxy[0].tolist()
                label = results.names[int(box.cls[0])]

                # Calculate center point
                center_x = (coords[0] + coords[2]) / 2
                center_y = (coords[1] + coords[3]) / 2

                current_detections.append({
                    "label": label,
                    "center": [center_x, center_y]
                })

            inventory_data = {
                "counts": dict(Counter([d['label'] for d in current_detections])),
                "entities": current_detections
            }
            logging.debug("Laskut laskettu")

            cv2.imwrite(ANNOTATED_IMG_NEW, results.plot())
            cv2.imwrite(ORIGINAL_IMG_NEW, frame)
            os.rename(ANNOTATED_IMG_NEW, ANNOTATED_IMG)
            os.rename(ORIGINAL_IMG_NEW, ORIGINAL_IMG)
            logging.debug("Kuvat kirjoitueltu")

#        time.sleep(sleeptime)
        
        
@app.route('/')
def index():
    # This now looks for templates/index.html
    return render_template('index.html')

@app.route('/image/original')
def serve_original():
    return send_file(ORIGINAL_IMG, mimetype='image/jpeg')

@app.route('/image/annotated')
def serve_annotated():
    as_attachment = request.args.get('download') == 'true'
    return send_file(ANNOTATED_IMG, mimetype='image/jpeg', as_attachment=as_attachment, download_name="detection.jpg")

@app.route('/api/inventory')
def get_inventory():
    return jsonify(inventory_data)

if __name__ == '__main__':
    threading.Thread(target=processing_worker, daemon=True).start()
    app.run(host='0.0.0.0', port=5001)
