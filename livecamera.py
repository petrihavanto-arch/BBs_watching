import cv2
import time
import threading
import logging
import os




# Set FFmpeg options before the class is used
os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp|timeout;5000000"

#os.environ['OPENCV_LOG_LEVEL'] = 'OFF' # Hides OpenCV/FFmpeg C++ errors
#os.environ['OPENCV_VIDEOIO_DEBUG'] = '0'

logger = logging.getLogger(__name__)

class LiveCamera:
    def __init__(self, url, watchdog_timeout=5.0):
        self.url = url
        self.cap = None
        self.latest_frame = None
        self.last_update_time = 0
        self.stopped = False
        self.watchdog_timeout = watchdog_timeout

        # Start background thread immediately
        self.thread = threading.Thread(target=self._update_loop, daemon=True)
        self.thread.start()

    def _connect(self):
        """Hard reset the VideoCapture object."""
        if self.cap is not None:
            self.cap.release()
        logger.info(f"Connecting to RTSP Stream...")
        self.cap = cv2.VideoCapture(self.url)
        if not self.cap.isOpened():
            logger.error("Failed to open RTSP stream.")
            return False
        self.last_update_time = time.time()
        return True

    def _update_loop(self):
        """Background thread for continuous frame grabbing."""
        while not self.stopped:
            if self.cap is None or not self.cap.isOpened():
                if not self._connect():
                    time.sleep(5)
                    continue

            if not self.cap.grab():
                logger.warning("Stream grab failed. Reconnecting...")
                time.sleep(2)
                self._connect()
                continue

            success, frame = self.cap.retrieve()
            if success:
                self.latest_frame = frame
                self.last_update_time = time.time()

    def get_frame(self):
        """Returns the frame and performs the Watchdog check."""
        if self.cap and self.cap.isOpened():
            if (time.time() - self.last_update_time) > self.watchdog_timeout:
                logger.warning("Watchdog: Stream frozen. Forcing reconnect...")
                self.cap.release()
                return None
        return self.latest_frame

    def stop(self):
        self.stopped = True
        if self.cap:
            self.cap.release()


