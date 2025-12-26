import cv2
import os
import time
import threading
from flask import Flask, send_file, jsonify, render_template_string
from ultralytics import YOLO
from collections import Counter
from dotenv import load_dotenv
load_dotenv()

# 2. Configuration (Use the 'Camera Account' username/password, NOT your email)
USER = os.getenv("TP_USER")
PASS = os.getenv("TP_PASS")
IP = "192.168.100.158"

# --- CONFIGURATION ---
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp"
RAM_DISK = "/mnt/ramdisk"
ORIGINAL_IMG = os.path.join(RAM_DISK, "original.jpg")
ANNOTATED_IMG = os.path.join(RAM_DISK, "annotated.jpg")
RTSP_URL = "rtsp://USER:PASS@IP:554/stream1"

# Global state
inventory_data = {}
model = YOLO("yolo11n.pt")
app = Flask(__name__)

# Persistent capture object
cap = cv2.VideoCapture(RTSP_URL)

def camera_worker():
    """Background thread that updates the inventory every 2 seconds."""
    global inventory_data
    while cap.isOpened():
        # 1. Clear the buffer to ensure we get the FRESH frame
        # (Otherwise we'd get a frame from 2 seconds ago)
        for _ in range(5): cap.grab()

        success, frame = cap.read()
        if success:
            # Save original snapshot to RAM disk
            cv2.imwrite(ORIGINAL_IMG, frame)

            # Run YOLO
            results = model(frame, verbose=False)[0]

            # Update Inventory (Counter)
            detections = [results.names[int(c)] for c in results.boxes.cls]
            inventory_data = dict(Counter(detections))

            # Save annotated image to RAM disk
            annotated_frame = results.plot()
            cv2.imwrite(ANNOTATED_IMG, annotated_frame)

        time.sleep(2)

# --- WEB SERVER ROUTES ---

@app.route('/')
def dashboard():
    """Simple HTML dashboard that refreshes images every 2 seconds via JS."""
    return render_template_string('''
    <!DOCTYPE html>
    <html>
    <head>
        <title>Tapo AI Inventory</title>
        <style>
            body { font-family: sans-serif; text-align: center; background: #121212; color: white; }
            .container { display: flex; justify-content: space-around; flex-wrap: wrap; }
            img { width: 45%; border: 2px solid #444; margin: 10px; }
            #inventory { font-size: 1.5em; color: #0f0; margin: 20px; }
        </style>
    </head>
    <body>
        <h1>Live Inventory Feed</h1>
        <div id="inventory">Loading inventory...</div>
        <div class="container">
            <div><h3>Original</h3><img id="orig" src="/image/original"></div>
            <div><h3>Detections</h3><img id="anno" src="/image/annotated"></div>
        </div>

        <script>
            function refresh() {
                const ts = new Date().getTime();
                document.getElementById('orig').src = "/image/original?t=" + ts;
                document.getElementById('anno').src = "/image/annotated?t=" + ts;
                
                fetch('/api/inventory').then(r => r.json()).then(data => {
                    let html = "Inventory: ";
                    for (const [item, count] of Object.entries(data)) {
                        html += `<b>${item}: ${count}</b> | `;
                    }
                    document.getElementById('inventory').innerHTML = html || "No objects detected";
                });
            }
            setInterval(refresh, 2000);
        </script>
    </body>
    </html>
    ''')

@app.route('/image/original')
def serve_original():
    return send_file(ORIGINAL_IMG, mimetype='image/jpeg')

@app.route('/image/annotated')
def serve_annotated():
    return send_file(ANNOTATED_IMG, mimetype='image/jpeg')

@app.route('/api/inventory')
def get_inventory():
    return jsonify(inventory_data)

if __name__ == '__main__':
    try:
        # Start background thread
        t = threading.Thread(target=camera_worker, daemon=True)
        t.start()
        # Start web server
        app.run(host='0.0.0.0', port=5000)
    finally:
        # This ensures the capture is released when you stop the script
        print("Releasing Camera...")
        cap.release()