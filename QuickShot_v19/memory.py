import ctypes
import json
import os
import time

MEMORY_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "memory.json")


def get_active_window_title() -> str:
    """Liest den Titel des aktuell aktiven Windows-Fensters aus."""
    try:
        user32 = ctypes.windll.user32
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            return "Allgemein"
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0:
            return "Allgemein"
        buf = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buf, length + 1)
        title = buf.value.strip()
        if not title or title == "QuickShot":
            return "Allgemein"
        return title
    except Exception:
        return "Allgemein"


def extract_app_name(window_title: str) -> str:
    """Vereinfacht den Fenstertitel auf den Programmnamen (z. B. 'Moodle - Google Chrome' -> 'Google Chrome')."""
    if not window_title:
        return "Allgemein"
    for sep in (" - ", " — ", " | "):
        if sep in window_title:
            parts = [p.strip() for p in window_title.split(sep) if p.strip()]
            if parts:
                return parts[-1]
    return window_title[:40]


class AppMemory:
    """Speichert programmspezifische Korrekturen & Klick-Tipps dauerhaft in memory.json."""
    def __init__(self, path: str = MEMORY_PATH):
        self.path = path
        self.data = {}
        self.load()

    def load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path, "r", encoding="utf-8") as f:
                    self.data = json.load(f)
                if not isinstance(self.data, dict):
                    self.data = {}
            except Exception:
                self.data = {}
        else:
            self.data = {}

    def save(self):
        try:
            with open(self.path, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def add_tip(self, app_name: str, tip: str):
        app = (app_name or "Allgemein").strip()
        tip = (tip or "").strip()
        if not tip:
            return
        self.load()
        entries = self.data.setdefault(app, [])
        if any(e.get("tip", "").lower() == tip.lower() for e in entries):
            return
        entries.append({
            "tip": tip,
            "created": time.strftime("%Y-%m-%d %H:%M"),
        })
        self.save()

    def delete_tip(self, app_name: str, index: int):
        self.load()
        if app_name in self.data and 0 <= index < len(self.data[app_name]):
            self.data[app_name].pop(index)
            if not self.data[app_name]:
                del self.data[app_name]
            self.save()

    def get_relevant_prompt(self, window_title: str) -> str:
        """Liefert gespeicherte Tipps für das aktive Programm + 'Allgemein' als Prompt-Block."""
        self.load()
        if not self.data:
            return ""
        wt_low = (window_title or "").lower()
        app_guess = extract_app_name(window_title).lower()
        matched_lines = []

        for app, entries in self.data.items():
            al = app.lower()
            if al == "allgemein" or al in wt_low or al in app_guess or app_guess in al:
                for e in entries:
                    matched_lines.append(f"- [{app}] {e.get('tip', '')}")

        if not matched_lines:
            return ""
        return (
            "\n\nGELERNTES GEDÄCHTNIS (beachte diese Nutzer-Korrekturen für dieses Programm!):\n"
            + "\n".join(matched_lines[-15:])
        )

    def all_entries(self) -> list:
        self.load()
        out = []
        for app, entries in self.data.items():
            for i, e in enumerate(entries):
                out.append((app, i, e.get("tip", ""), e.get("created", "")))
        return out
