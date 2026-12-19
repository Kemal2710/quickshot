import base64
import io
import threading
import time
import pyautogui
from PIL import Image


class LiveScreenStream:
    """Kontinuierlicher Live-Feed des gesamten Desktops (Skydive-Prinzip)."""
    def __init__(self, fps: float = 1.5, max_width: int = 1280, quality: int = 62):
        self.interval = 1.0 / max(fps, 0.2)
        self.max_width = max_width
        self.quality = quality
        self._running = False
        self._lock = threading.Lock()
        self._latest_b64 = ""
        self._latest_ts = 0.0
        self._thread = None

    def start(self):
        if self._running:
            return
        self._running = True
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False

    def _capture_once(self) -> str:
        img = pyautogui.screenshot()
        if img.width > self.max_width:
            ratio = self.max_width / float(img.width)
            img = img.resize((self.max_width, int(img.height * ratio)), Image.BILINEAR)
        buf = io.BytesIO()
        img.convert("RGB").save(buf, format="JPEG", quality=self.quality, optimize=False)
        return base64.b64encode(buf.getvalue()).decode("ascii")

    def _loop(self):
        while self._running:
            t0 = time.time()
            try:
                frame = self._capture_once()
                with self._lock:
                    self._latest_b64 = frame
                    self._latest_ts = t0
            except Exception:
                pass
            elapsed = time.time() - t0
            wait = self.interval - elapsed
            if wait > 0.05:
                time.sleep(wait)

    def get_latest(self) -> str:
        with self._lock:
            if self._latest_b64 and (time.time() - self._latest_ts) < 3.0:
                return self._latest_b64
        try:
            frame = self._capture_once()
            with self._lock:
                self._latest_b64 = frame
                self._latest_ts = time.time()
            return frame
        except Exception:
            return ""
