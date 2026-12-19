import ctypes
import tkinter as tk

TRANSPARENT_KEY = "#010101"


class ScreenOverlay(tk.Toplevel):
    """Vollbild-Click-Through-Overlay (wie OpenAI Skydive)."""
    def __init__(self, parent: tk.Tk):
        super().__init__(parent)
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.configure(bg=TRANSPARENT_KEY)
        try:
            self.attributes("-transparentcolor", TRANSPARENT_KEY)
        except Exception:
            pass

        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{sw}x{sh}+0+0")

        self.canvas = tk.Canvas(
            self, width=sw, height=sh, bg=TRANSPARENT_KEY,
            highlightthickness=0, bd=0
        )
        self.canvas.pack(fill="both", expand=True)
        self.update_idletasks()
        self._make_click_through()

    def _make_click_through(self):
        try:
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            if not hwnd:
                hwnd = self.winfo_id()
            GWL_EXSTYLE = -20
            WS_EX_LAYERED = 0x00080000
            WS_EX_TRANSPARENT = 0x00000020
            style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
            ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style | WS_EX_LAYERED | WS_EX_TRANSPARENT)
        except Exception:
            pass

    def draw_circle(self, x: int, y: int, r: int = 38, color: str = "#0a84ff", label: str = ""):
        x, y, r = int(x), int(y), max(12, int(r))
        self.canvas.create_oval(x - r, y - r, x + r, y + r, outline=color, width=4)
        if label:
            self.draw_text(x, max(24, y - r - 18), label, color=color)

    def draw_rect(self, x1: int, y1: int, x2: int, y2: int, color: str = "#0a84ff", label: str = ""):
        x1, y1, x2, y2 = int(x1), int(y1), int(x2), int(y2)
        self.canvas.create_rectangle(x1, y1, x2, y2, outline=color, width=3)
        if label:
            self.draw_text(x1 + 8, max(20, y1 - 18), label, color=color)

    def draw_text(self, x: int, y: int, text: str, color: str = "#f5f5f7", bg: str = "#16161a"):
        x, y = int(x), int(y)
        tid = self.canvas.create_text(
            x, y, text=text, fill=color, font=("Segoe UI", 11, "bold"), anchor="w"
        )
        bbox = self.canvas.bbox(tid)
        if bbox:
            pad_x, pad_y = 8, 4
            rid = self.canvas.create_rectangle(
                bbox[0] - pad_x, bbox[1] - pad_y,
                bbox[2] + pad_x, bbox[3] + pad_y,
                fill=bg, outline=color, width=1
            )
            self.canvas.tag_lower(rid, tid)

    def clear(self):
        self.canvas.delete("all")
