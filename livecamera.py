import cv2
import logging
import threading
from collections import deque
from pathlib import Path
import time

logger = logging.getLogger(__name__)


class LiveCamera:
    def __init__(self, url):
        self.url = url
        # maxlen=1 creates a "leaky bucket": only the newest frame stays
        self.frame_queue = deque(maxlen=1)
        self.stopped = False
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.last_frame_hash = None
        self.last_change_time = time.time()
        self.thread.start()

    def _run(self):
        cap = cv2.VideoCapture(self.url)

        while not self.stopped:
            # .grab() is fast, it just moves the pointer in the buffer
            if not cap.grab():
                time.sleep(0.01)
                continue

            # .retrieve() decodes the image
            success, frame = cap.retrieve()

            if success:
                # PUT IT HERE: This is thread-safe and incredibly fast
                frame_hash = hash(frame.tobytes()[::1000])  # sample every 1000th byte, fast
                if frame_hash != self.last_frame_hash:
                    self.last_frame_hash = frame_hash
                    self.last_change_time = time.time()
                self.frame_queue.append(frame)
                self.last_success_time = time.time()

            # No need for a long sleep here, let it run as fast as the camera
            time.sleep(0.001)

        cap.release()

    def get_frame(self):
        # The main loop calls this to get the latest without locking
        if self.frame_queue and (time.time() - self.last_change_time < 30):
            return self.frame_queue[0]
        return None  # frames not changing, treat as dead stream


class VideoFileCamera:
    """Replays a video file frame by frame, looping back to the start at EOF."""

    def __init__(self, path):
        self.path = Path(path)
        self.cap = cv2.VideoCapture(str(self.path))
        if not self.cap.isOpened():
            raise ValueError(f"Videotiedoston avaus epäonnistui: {self.path}")
        self.stopped = False

    def _rewind(self):
        self.cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        success, frame = self.cap.read()
        if not success:
            # Some codecs don't seek reliably to frame 0 - reopen instead.
            self.cap.release()
            self.cap = cv2.VideoCapture(str(self.path))
            success, frame = self.cap.read()
        return success, frame

    def get_frame(self):
        if self.stopped:
            return None

        success, frame = self.cap.read()
        if success:
            return frame

        # End of file (or a failed decode): start over from the beginning.
        success, frame = self._rewind()
        if success:
            logger.debug("Video file looped back to start: %s", self.path)
            return frame
        return None

    def stop(self):
        self.stopped = True
        self.cap.release()

