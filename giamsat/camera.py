"""Đọc hình liên tục từ camera (RTSP) hoặc file video, tự kết nối lại khi rớt."""
import logging
import os
import threading
import time

import cv2

log = logging.getLogger(__name__)

# Dùng TCP cho RTSP để hình ổn định hơn qua wifi
os.environ.setdefault("OPENCV_FFMPEG_CAPTURE_OPTIONS", "rtsp_transport;tcp")


class FrameGrabber:
    """Luồng nền luôn giữ khung hình mới nhất, tránh trễ do bộ đệm RTSP."""

    def __init__(self, source):
        self.source = source
        self.is_file = os.path.exists(str(source))
        self.frame = None
        self.frame_time = 0.0
        self.online = False
        self.last_ok = time.time()
        self._stop = threading.Event()
        self._lock = threading.Lock()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def _open(self):
        src = self.source
        if isinstance(src, str) and src.isdigit():
            src = int(src)  # webcam
        cap = cv2.VideoCapture(src)
        if not cap.isOpened():
            cap.release()
            return None
        return cap

    def _run(self):
        backoff = 2
        while not self._stop.is_set():
            cap = self._open()
            if cap is None:
                self.online = False
                log.warning("Không mở được nguồn hình %s, thử lại sau %ss", _mask(self.source), backoff)
                self._stop.wait(backoff)
                backoff = min(backoff * 2, 60)
                continue
            backoff = 2
            delay = 0
            if self.is_file:
                fps = cap.get(cv2.CAP_PROP_FPS) or 25
                delay = 1.0 / fps
            fails = 0
            while not self._stop.is_set():
                ok, frame = cap.read()
                if not ok:
                    if self.is_file:  # hết file thì phát lại từ đầu
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                        continue
                    fails += 1
                    if fails > 20:
                        break
                    time.sleep(0.1)
                    continue
                fails = 0
                with self._lock:
                    self.frame = frame
                    self.frame_time = time.time()
                self.online = True
                self.last_ok = self.frame_time
                if delay:
                    time.sleep(delay)
            cap.release()
            self.online = False

    def latest(self):
        with self._lock:
            if self.frame is None:
                return None, 0.0
            return self.frame.copy(), self.frame_time

    def stop(self):
        self._stop.set()


def _mask(source):
    """Ẩn mật khẩu khi ghi log: rtsp://admin:***@ip/..."""
    s = str(source)
    if "@" in s and "://" in s:
        scheme, rest = s.split("://", 1)
        cred, host = rest.split("@", 1)
        user = cred.split(":", 1)[0]
        return f"{scheme}://{user}:***@{host}"
    return s
