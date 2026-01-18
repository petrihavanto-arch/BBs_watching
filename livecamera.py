import cv2
import time
import threading
import logging
import os

# Disable OpenCL and multi-threading within OpenCV to prevent C++ level Segfaults
cv2.ocl.setUseOpenCL(False)
cv2.setNumThreads(0)

# Use TCP for stability
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;udp|timeout;5000000"

logger = logging.getLogger(__name__)
#logging.basicConfig(encoding='utf-8', format='%(asctime)s %(funcName)s %(lineno)d %(message)s')

class LiveCamera:
    def __init__(self, url, watchdog_timeout=5.0):
        self.url = url
        self.latest_frame = None
        self.stopped = False
        self.watchdog_timeout = watchdog_timeout

        # Internal state
        self.last_success_time = time.time()
        self.lock = threading.Lock()

        # Start background thread
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _run(self):
        """
        The ONLY thread that ever touches self.cap.
        """
        cap = None

        while not self.stopped:
            # 1. Connection Management
            if cap is None or not cap.isOpened():
                if cap is not None:
                    cap.release()
                logger.info("Connecting to RTSP...")
                cap = cv2.VideoCapture(self.url)
                self.last_success_time = time.time()
                continue

            # 2. Watchdog: Internal check
            if (time.time() - self.last_success_time) > self.watchdog_timeout:
                logger.warning("Watchdog: No frames received. Hard reset...")
                cap.release()
                cap = None
                continue

            # 3. Grabbing and Decoding
            # grab() is the part that usually hangs; if it fails, we reset
            if not cap.grab():
                # Don't log this too often to avoid flooding
                time.sleep(0.5)
                continue

            success, frame = cap.retrieve()
            if success:
                with self.lock:
                    self.latest_frame = frame.copy() # Copy to prevent memory corruption
                self.last_success_time = time.time()

            # Tiny sleep to yield to main thread
            time.sleep(0.005)

        # Cleanup on stop
        if cap is not None:
            cap.release()

    def get_frame(self):
        """
        Safe for the main thread. No 'cap' access here.
        """

        logging.debug("Kuva")
        with self.lock:
            return self.latest_frame

    def stop(self):
        self.stopped = True