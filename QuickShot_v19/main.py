import ctypes
import json
import os
import queue
import re
import threading
import time
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
import keyboard
import pyperclip

from llm import (
    LLMClient, save_settings, preview_provider,
    has_configured_key, PROVIDER_PRESETS, get_mouse_speed, format_error
)
from memory import AppMemory, get_active_window_title, extract_app_name
from screen_stream import LiveScreenStream
from overlay import ScreenOverlay
from tools import (
    run_shell, fetch_webpage, read_active_browser_tab,
    gui_click, gui_move, gui_type, gui_hotkey, gui_scroll, gui_open,
    is_dangerous
)
from voice import VoiceRecorder

# Sleek Skydive / Apple dark palette
BG = "#0c0c0e"
CARD = "#16161a"
FIELD = "#202026"
BORDER = "#2e2e36"
ACCENT = "#0a84ff"
GREEN = "#30d158"
RED = "#ff453a"
TEXT = "#f5f5f7"
SUB = "#98989d"
MUTED = "#6e6e73"

SYSTEM_PROMPT = """Du bist QuickShot Skydive — ein lernfähiger Echtzeit-Desktop-Agent (1:1 inspiriert von OpenAI Skydive).
Du siehst bei Vision-Modellen einen **Live-Video-Feed** des gesamten Desktops.

SO ARBEITEST DU:
1. Handle direkt, schnell und entschlossen – kein Zögern.
2. **LERN-GEDÄCHTNIS:** Wenn der Nutzer dich korrigiert oder dir einen Tipp gibt, wo/wie du in einem Programm genauer klicken sollst (z. B. "nein, klick weiter links", "merke dir für Excel...", "hier musst du erst auf X klicken"), rufe ZUERST `learn_tip` auf, um diese Regel dauerhaft zu speichern, und wende sie dann sofort an!
3. Wenn der Nutzer fragt *„wo muss ich klicken / zeig mir …“*, nutze `overlay_circle` oder `overlay_rect` mit `label`.
4. Wenn der Nutzer ein Browser-Quiz / eine offene Seite lösen will: mit Vision direkt antworten, ohne Vision einmal `read_browser_tab` nutzen und sofort mit `finish` abschließen.
5. Wenn du `[LIVE-UPDATE]` erhältst, passe deinen Plan sofort an!
6. Schreibe in `status` genau EINEN kurzen Satz (max. 5 Wörter), was du gerade tust.

Antworte IMMER mit GENAU EINEM JSON-Objekt (ohne Markdown):
{
  "status": "Kurzer Live-Status",
  "action": "click" | "move" | "type" | "hotkey" | "scroll" | "open_app" | "read_browser_tab" | "shell" | "fetch_url" | "overlay_circle" | "overlay_rect" | "overlay_text" | "clear_overlay" | "learn_tip" | "finish",
  "args": { ... }
}

Aktionen:
- "learn_tip": {"app": "Programmname (z. B. Google Chrome, Excel, Allgemein)", "tip": "Präzise gelernte Regel / Klick-Bereich"}
- "click": {"x": 500, "y": 400}
- "move": {"x": 500, "y": 400}
- "type": {"text": "Hallo", "press_enter": false}
- "hotkey": {"keys": ["ctrl", "t"]}
- "scroll": {"direction": "down" | "up", "amount": 6}
- "open_app": {"app_name": "calc"}
- "read_browser_tab": {}
- "shell": {"command": "Windows-CMD-Befehl"}
- "fetch_url": {"url": "https://..."}
- "overlay_circle": {"x": 500, "y": 400, "r": 38, "color": "#0a84ff", "label": "Hier klicken"}
- "overlay_rect": {"x1": 100, "y1": 100, "x2": 300, "y2": 200, "color": "#30d158", "label": "Bereich"}
- "overlay_text": {"x": 40, "y": 80, "text": "Kurzer Hinweis", "color": "#f5f5f7"}
- "clear_overlay": {}
- "finish": {"summary": "Kurze, klare Antwort."}
"""

def extract_json(text: str) -> dict:
    text = text.strip()
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if match:
        return json.loads(match.group(0))
    raise ValueError("Kein gültiges JSON.")


def show_in_windows_taskbar(win: tk.Tk):
    try:
        hwnd = ctypes.windll.user32.GetParent(win.winfo_id())
        if not hwnd:
            hwnd = win.winfo_id()
        GWL_EXSTYLE = -20
        WS_EX_APPWINDOW = 0x00040000
        WS_EX_TOOLWINDOW = 0x00000080
        style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        style = (style & ~WS_EX_TOOLWINDOW) | WS_EX_APPWINDOW
        ctypes.windll.user32.SetWindowLongW(hwnd, GWL_EXSTYLE, style)
        win.wm_withdraw()
        win.after(10, win.wm_deiconify)
    except Exception:
        pass


class MemoryDialog(tk.Toplevel):
    """Anzeigen, Hinzufügen & Löschen von gelernten Programm-Tipps."""
    def __init__(self, parent: tk.Tk, memory: AppMemory):
        super().__init__(parent)
        self.memory = memory
        self.title("QuickShot · Lern-Gedächtnis")
        self.configure(bg=BG)
        self.attributes("-topmost", True)
        self.geometry("540x480+140+80")

        head = tk.Frame(self, bg=CARD, padx=18, pady=12)
        head.pack(fill="x")
        tk.Label(head, text="Lern-Gedächtnis", font=("Segoe UI", 14, "bold"), fg=TEXT, bg=CARD, anchor="w").pack(fill="x")
        tk.Label(head, text="Korrekturen & Klick-Bereiche, die sich QuickShot für Programme merkt.", font=("Segoe UI", 8), fg=SUB, bg=CARD, anchor="w").pack(fill="x")

        body = tk.Frame(self, bg=BG, padx=18, pady=12)
        body.pack(fill="both", expand=True)

        self.listbox = tk.Listbox(body, font=("Segoe UI", 9), bg=CARD, fg=TEXT, selectbackground=ACCENT, relief="flat", borderwidth=0, highlightbackground=BORDER, highlightthickness=1)
        self.listbox.pack(fill="both", expand=True, pady=(0, 10))

        add_frame = tk.Frame(body, bg=BG)
        add_frame.pack(fill="x", pady=(0, 8))
        self.app_var = tk.StringVar(value=extract_app_name(get_active_window_title()))
        tk.Entry(add_frame, textvariable=self.app_var, width=18, font=("Segoe UI", 9), bg=FIELD, fg=TEXT, insertbackground=TEXT, relief="flat", highlightbackground=BORDER, highlightthickness=1).pack(side="left", ipady=4, padx=(0, 6))
        self.tip_var = tk.StringVar()
        tk.Entry(add_frame, textvariable=self.tip_var, font=("Segoe UI", 9), bg=FIELD, fg=TEXT, insertbackground=TEXT, relief="flat", highlightbackground=BORDER, highlightthickness=1).pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 6))
        tk.Button(add_frame, text="Merken", font=("Segoe UI", 8, "bold"), bg=ACCENT, fg="#ffffff", relief="flat", padx=10, pady=4, command=self._add).pack(side="right")

        btn_row = tk.Frame(body, bg=BG)
        btn_row.pack(fill="x")
        tk.Button(btn_row, text="Ausgewähltes löschen", font=("Segoe UI", 8, "bold"), bg=FIELD, fg=RED, relief="flat", padx=10, pady=5, command=self._delete).pack(side="left")
        tk.Button(btn_row, text="Schließen", font=("Segoe UI", 8), bg=CARD, fg=SUB, relief="flat", padx=12, pady=5, command=self.destroy).pack(side="right")

        self._items = []
        self._refresh()

    def _refresh(self):
        self.listbox.delete(0, tk.END)
        self._items = self.memory.all_entries()
        if not self._items:
            self.listbox.insert(tk.END, "  (Noch keine Einträge gespeichert)")
            return
        for app, idx, tip, created in self._items:
            self.listbox.insert(tk.END, f"[{app}] {tip}  ({created})")

    def _add(self):
        tip = self.tip_var.get().strip()
        if tip:
            self.memory.add_tip(self.app_var.get().strip() or "Allgemein", tip)
            self.tip_var.set("")
            self._refresh()

    def _delete(self):
        sel = self.listbox.curselection()
        if not sel or not self._items:
            return
        app, idx, _, _ = self._items[sel[0]]
        self.memory.delete_tip(app, idx)
        self._refresh()


class SettingsDialog(tk.Toplevel):
    def __init__(self, parent: tk.Tk, memory: AppMemory, on_done):
        super().__init__(parent)
        self.memory = memory
        self.on_done = on_done
        self.show_key = False

        self.title("QuickShot Skydive · Einstellungen")
        self.configure(bg=BG)
        self.attributes("-topmost", True)
        self.resizable(True, True)
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

        header = tk.Frame(self, bg=CARD, padx=22, pady=16)
        header.pack(fill="x")
        tk.Label(header, text="Skydive · Einstellungen", font=("Segoe UI", 15, "bold"), fg=TEXT, bg=CARD, anchor="w").pack(fill="x")
        tk.Label(header, text="Anbieter, API-Schlüssel & Mausgeschwindigkeit.", font=("Segoe UI", 9), fg=SUB, bg=CARD, anchor="w").pack(fill="x", pady=(2, 0))

        body = tk.Frame(self, bg=BG, padx=22, pady=16)
        body.pack(fill="both", expand=True)

        tk.Label(body, text="Anbieter", font=("Segoe UI", 9, "bold"), fg=TEXT, bg=BG, anchor="w").pack(fill="x")
        self.provider_var = tk.StringVar(value=os.getenv("PROVIDER_NAME", "") or "OpenAI")
        if self.provider_var.get() not in PROVIDER_PRESETS:
            self.provider_var.set("Automatisch erkennen")
        self.provider_combo = ttk.Combobox(body, textvariable=self.provider_var, values=list(PROVIDER_PRESETS.keys()), state="readonly", font=("Segoe UI", 10))
        self.provider_combo.pack(fill="x", pady=(4, 12), ipady=3)
        self.provider_combo.bind("<<ComboboxSelected>>", self._on_provider_change)

        tk.Label(body, text="API-Schlüssel", font=("Segoe UI", 9, "bold"), fg=TEXT, bg=BG, anchor="w").pack(fill="x")
        key_row = tk.Frame(body, bg=BG)
        key_row.pack(fill="x", pady=(4, 6))
        self.key_var = tk.StringVar(value=os.getenv("API_KEY", ""))
        self.key_var.trace_add("write", self._update_preview)
        self.key_entry = tk.Entry(key_row, textvariable=self.key_var, show="•", font=("Consolas", 10), bg=FIELD, fg=TEXT, insertbackground=TEXT, relief="flat", highlightbackground=BORDER, highlightthickness=1)
        self.key_entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.btn_toggle = tk.Button(key_row, text="Anzeigen", font=("Segoe UI", 8, "bold"), bg=FIELD, fg=SUB, relief="flat", padx=10, command=self._toggle_show)
        self.btn_toggle.pack(side="right", padx=(6, 0), ipady=4)

        self.lbl_detect = tk.Label(body, text="", font=("Segoe UI", 8), fg=ACCENT, bg=BG, anchor="w")
        self.lbl_detect.pack(fill="x", pady=(0, 10))

        tk.Label(body, text="API-Endpunkt (optional)", font=("Segoe UI", 8), fg=MUTED, bg=BG, anchor="w").pack(fill="x")
        self.base_var = tk.StringVar(value=os.getenv("BASE_URL", ""))
        self.base_var.trace_add("write", self._update_preview)
        tk.Entry(body, textvariable=self.base_var, font=("Consolas", 9), bg=FIELD, fg=TEXT, insertbackground=TEXT, relief="flat", highlightbackground=BORDER, highlightthickness=1).pack(fill="x", pady=(2, 8), ipady=4)

        tk.Label(body, text="Modell (optional)", font=("Segoe UI", 8), fg=MUTED, bg=BG, anchor="w").pack(fill="x")
        self.model_var = tk.StringVar(value=os.getenv("MODEL", ""))
        self.model_var.trace_add("write", self._update_preview)
        tk.Entry(body, textvariable=self.model_var, font=("Consolas", 9), bg=FIELD, fg=TEXT, insertbackground=TEXT, relief="flat", highlightbackground=BORDER, highlightthickness=1).pack(fill="x", pady=(2, 12), ipady=4)

        tk.Label(body, text="Mausgeschwindigkeit (0.0 = sofort, 0.8 = langsam & sichtbar)", font=("Segoe UI", 8), fg=MUTED, bg=BG, anchor="w").pack(fill="x")
        self.speed_var = tk.DoubleVar(value=get_mouse_speed())
        tk.Scale(body, from_=0.0, to=0.8, resolution=0.05, orient="horizontal", variable=self.speed_var, bg=BG, fg=TEXT, troughcolor=FIELD, highlightthickness=0).pack(fill="x", pady=(2, 10))

        self.lbl_status = tk.Label(body, text="Bereit.", font=("Segoe UI", 8), fg=SUB, bg=BG, anchor="w", wraplength=440, justify="left")
        self.lbl_status.pack(fill="x", pady=(0, 12))

        btn_row = tk.Frame(body, bg=BG)
        btn_row.pack(fill="x")
        self.btn_test = tk.Button(btn_row, text="Testen", font=("Segoe UI", 9, "bold"), bg=FIELD, fg=TEXT, relief="flat", pady=8, padx=12, command=self._test)
        self.btn_test.pack(side="left", padx=(0, 6))
        tk.Button(btn_row, text="Gedächtnis", font=("Segoe UI", 9, "bold"), bg=FIELD, fg=ACCENT, relief="flat", pady=8, padx=10, command=lambda: MemoryDialog(self, self.memory)).pack(side="left", padx=(0, 6))
        self.btn_save = tk.Button(btn_row, text="Speichern", font=("Segoe UI", 9, "bold"), bg=ACCENT, fg="#ffffff", relief="flat", pady=8, command=self._save)
        self.btn_save.pack(side="left", fill="x", expand=True, padx=(0, 6))
        tk.Button(btn_row, text="Schließen", font=("Segoe UI", 9), bg=CARD, fg=SUB, relief="flat", pady=8, padx=10, command=self._on_cancel).pack(side="right")

        self._on_provider_change()
        self.update_idletasks()
        self.geometry(f"{max(520, self.winfo_reqwidth())}x{max(580, self.winfo_reqheight()+16)}+120+60")
        self.minsize(500, 540)
        self.key_entry.focus_force()

    def _on_provider_change(self, *_):
        c = self.provider_var.get()
        if c in PROVIDER_PRESETS and c != "Automatisch erkennen":
            p = PROVIDER_PRESETS[c]
            self.base_var.set(p["base_url"])
            self.model_var.set(p["model"])
        self._update_preview()

    def _toggle_show(self):
        self.show_key = not self.show_key
        self.key_entry.config(show="" if self.show_key else "•")
        self.btn_toggle.config(text="Verbergen" if self.show_key else "Anzeigen")

    def _update_preview(self, *_):
        cfg = preview_provider(self.key_var.get(), self.base_var.get(), self.model_var.get(), self.provider_var.get())
        self.lbl_detect.config(text=f"{cfg['display']}  ·  {cfg['model']}", fg=GREEN if self.key_var.get().strip() else SUB)

    def _test(self):
        cfg = preview_provider(self.key_var.get(), self.base_var.get(), self.model_var.get(), self.provider_var.get())
        self.btn_test.config(state="disabled")
        self.lbl_status.config(text="Teste…", fg=ACCENT)

        def _w():
            try:
                ok, msg = LLMClient(cfg).test_connection()
            except Exception as e:
                ok, msg = False, format_error(e)
            self.after(0, lambda: (self.btn_test.config(state="normal"), self.lbl_status.config(text=msg, fg=GREEN if ok else RED)))
        threading.Thread(target=_w, daemon=True).start()

    def _save(self):
        save_settings(self.key_var.get(), self.base_var.get(), self.model_var.get(), self.provider_var.get(), float(self.speed_var.get()))
        self.destroy()
        self.on_done()

    def _on_cancel(self):
        self.destroy()
        self.on_done()


class SkydiveApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("QuickShot")
        self.root.overrideredirect(True)
        self.root.attributes("-topmost", True)
        self.root.configure(bg=CARD)

        self.sw = self.root.winfo_screenwidth()
        self.w = 620
        self.h_compact = 108
        self.h_logs = 340
        self.logs_open = False
        self.root.geometry(f"{self.w}x{self.h_compact}+{(self.sw - self.w)//2}+16")

        self.root.after(20, lambda: show_in_windows_taskbar(self.root))
        self.root.bind("<Map>", self._on_taskbar_restore)

        self.memory = AppMemory()
        self.overlay = ScreenOverlay(root)
        self.stream = LiveScreenStream(fps=1.5, max_width=1280, quality=62)
        self.voice = VoiceRecorder()
        self.llm = None
        self.mouse_speed = get_mouse_speed()

        self.stop_event = threading.Event()
        self.steer_queue = queue.Queue()
        self.running = False
        self.visible = True
        self._voice_active = False
        self._last_esc = 0.0
        self._pulse = True

        outer = tk.Frame(root, bg=CARD, highlightbackground=BORDER, highlightthickness=1)
        outer.pack(fill="both", expand=True)

        top = tk.Frame(outer, bg=CARD, padx=14, pady=8)
        top.pack(fill="x")

        self.dot = tk.Label(top, text="●", font=("Segoe UI", 10), fg=ACCENT, bg=CARD)
        self.dot.pack(side="left", padx=(0, 6))

        self.lbl_status = tk.Label(top, text="Skydive bereit", font=("Segoe UI", 9, "bold"), fg=TEXT, bg=CARD, anchor="w")
        self.lbl_status.pack(side="left", fill="x", expand=True)

        self.lbl_mode = tk.Label(top, text="", font=("Segoe UI", 8), fg=MUTED, bg=CARD)
        self.lbl_mode.pack(side="left", padx=(0, 8))

        self.btn_logs = tk.Button(top, text="Logs", font=("Segoe UI", 8, "bold"), bg=FIELD, fg=SUB, relief="flat", padx=8, pady=2, command=self.toggle_logs)
        self.btn_logs.pack(side="right", padx=(4, 0))
        tk.Button(top, text="Clear", font=("Segoe UI", 8), bg=FIELD, fg=SUB, relief="flat", padx=7, pady=2, command=self.overlay.clear).pack(side="right", padx=(4, 0))
        tk.Button(top, text="⚙", font=("Segoe UI", 9), bg=FIELD, fg=SUB, relief="flat", padx=7, pady=1, command=self.open_settings).pack(side="right", padx=(4, 0))
        self.btn_stop = tk.Button(top, text="Stopp", font=("Segoe UI", 8, "bold"), bg=FIELD, fg=RED, relief="flat", padx=8, pady=2, command=self.stop_agent)
        self.btn_stop.pack(side="right")

        mid = tk.Frame(outer, bg=CARD, padx=14, pady=4)
        mid.pack(fill="x")

        self.btn_mic = tk.Button(mid, text="🎙", font=("Segoe UI", 10), bg=FIELD, fg=TEXT, relief="flat", padx=10, pady=4, command=self.toggle_voice)
        self.btn_mic.pack(side="left", padx=(0, 8))

        self.entry = tk.Entry(mid, font=("Segoe UI", 11), bg=FIELD, fg=TEXT, insertbackground=ACCENT, relief="flat", highlightbackground=BORDER, highlightthickness=1)
        self.entry.pack(side="left", fill="x", expand=True, ipady=6)
        self.entry.bind("<Return>", self._on_enter)

        self.btn_go = tk.Button(mid, text="→", font=("Segoe UI", 11, "bold"), bg=ACCENT, fg="#ffffff", relief="flat", padx=14, pady=3, command=self.submit)
        self.btn_go.pack(side="right", padx=(8, 0))

        self.log_frame = tk.Frame(outer, bg=BG, padx=14, pady=10)
        log_head = tk.Frame(self.log_frame, bg=BG)
        log_head.pack(fill="x", pady=(0, 6))
        tk.Label(log_head, text="Live-Protokoll", font=("Segoe UI", 8, "bold"), fg=SUB, bg=BG).pack(side="left")
        tk.Button(log_head, text="Gedächtnis", font=("Segoe UI", 8), bg=FIELD, fg=ACCENT, relief="flat", padx=7, pady=1, command=lambda: MemoryDialog(self.root, self.memory)).pack(side="right", padx=(4, 0))
        tk.Button(log_head, text="Leeren", font=("Segoe UI", 8), bg=FIELD, fg=SUB, relief="flat", padx=7, pady=1, command=self.clear_logs).pack(side="right", padx=(4, 0))
        tk.Button(log_head, text="Kopieren", font=("Segoe UI", 8), bg=FIELD, fg=TEXT, relief="flat", padx=7, pady=1, command=self.copy_logs).pack(side="right")

        self.log_box = scrolledtext.ScrolledText(
            self.log_frame, height=11, font=("Consolas", 8),
            bg=CARD, fg=TEXT, relief="flat", wrap="word", padx=8, pady=6,
            borderwidth=0, highlightbackground=BORDER, highlightthickness=1
        )
        self.log_box.pack(fill="both", expand=True)

        top.bind("<Button-1>", self._start_drag)
        top.bind("<B1-Motion>", self._do_drag)

        try:
            keyboard.add_hotkey("ctrl+shift+space", self.toggle_capsule)
            keyboard.add_hotkey("f8", lambda: self.root.after(0, self.toggle_voice))
            keyboard.add_hotkey("esc", self._on_esc)
        except Exception:
            pass

        self._init_llm()
        self._animate_dot()
        if not has_configured_key():
            self.root.after(200, self.open_settings)

    def _on_taskbar_restore(self, _):
        self.visible = True
        self.root.lift()
        self.root.attributes("-topmost", True)

    def toggle_logs(self):
        self.logs_open = not self.logs_open
        x, y = self.root.winfo_x(), self.root.winfo_y()
        if self.logs_open:
            self.log_frame.pack(fill="both", expand=True)
            self.btn_logs.config(fg=ACCENT)
            self.root.geometry(f"{self.w}x{self.h_logs}+{x}+{y}")
        else:
            self.log_frame.pack_forget()
            self.btn_logs.config(fg=SUB)
            self.root.geometry(f"{self.w}x{self.h_compact}+{x}+{y}")

    def log(self, text: str):
        ts = time.strftime("%H:%M:%S")
        line = f"[{ts}] {text}\n"
        def _app():
            self.log_box.insert(tk.END, line)
            self.log_box.see(tk.END)
        self.root.after(0, _app)

    def clear_logs(self):
        self.log_box.delete("1.0", tk.END)

    def copy_logs(self):
        txt = self.log_box.get("1.0", tk.END).strip()
        if txt:
            try:
                pyperclip.copy(txt)
                self.set_status("Logs kopiert.")
            except Exception:
                pass

    def _start_drag(self, event):
        self._dx, self._dy = event.x, event.y

    def _do_drag(self, event):
        x = self.root.winfo_x() + event.x - self._dx
        y = self.root.winfo_y() + event.y - self._dy
        self.root.geometry(f"+{x}+{y}")

    def _on_esc(self):
        now = time.time()
        if now - self._last_esc < 1.0:
            self.root.after(0, self.stop_agent)
        self._last_esc = now

    def _animate_dot(self):
        if self.running or self._voice_active:
            self._pulse = not self._pulse
            col = RED if self._voice_active else (ACCENT if self._pulse else SUB)
            self.dot.config(fg=col)
        else:
            self.dot.config(fg=GREEN if self.llm else RED)
        self.root.after(420, self._animate_dot)

    def _init_llm(self):
        try:
            self.llm = LLMClient()
            self.mouse_speed = get_mouse_speed()
            if self.llm.supports_vision:
                self.stream.start()
                self.lbl_mode.config(text="Live-Video")
            else:
                self.stream.stop()
                self.lbl_mode.config(text="Text-Modus")
            self.set_status(f"Bereit · {self.llm.cfg['display']}")
            self.log(f"Modell bereit: {self.llm.provider_label} ({'Vision' if self.llm.supports_vision else 'Text'})")
        except Exception as e:
            self.llm = None
            self.set_status(f"Setup nötig: {e}")

    def open_settings(self):
        SettingsDialog(self.root, self.memory, on_done=self._init_llm)

    def toggle_capsule(self):
        def _t():
            if self.visible:
                self.root.withdraw()
                self.visible = False
            else:
                self.root.deiconify()
                self.root.lift()
                self.root.attributes("-topmost", True)
                self.entry.focus_force()
                self.visible = True
        self.root.after(0, _t)

    def set_status(self, text: str):
        self.root.after(0, lambda: self.lbl_status.config(text=text[:56]))

    def _on_enter(self, _):
        self.submit()

    def toggle_voice(self):
        if not self._voice_active:
            try:
                self.voice.start()
                self._voice_active = True
                self.btn_mic.config(bg=RED, fg="#ffffff")
                self.set_status("Höre zu… (nochmal F8)")
                self.log("Spracheingabe gestartet.")
            except Exception as e:
                self.set_status(f"Mikrofon-Fehler: {e}")
        else:
            self._voice_active = False
            self.btn_mic.config(bg=FIELD, fg=TEXT)
            self.set_status("Verarbeite Sprache…")

            def _w():
                ok, text = self.voice.stop_and_transcribe("de-DE")
                def _done():
                    if ok and text:
                        self.log(f"Sprache erkannt: {text}")
                        self.entry.delete(0, tk.END)
                        self.entry.insert(0, text)
                        self.submit()
                    else:
                        self.set_status(text or "Bereit")
                self.root.after(0, _done)
            threading.Thread(target=_w, daemon=True).start()

    def stop_agent(self):
        self.stop_event.set()
        self.running = False
        self.overlay.clear()
        self.set_status("Gestoppt (2x ESC)")
        self.log("STOPP ausgelöst.")

    def submit(self):
        task = self.entry.get().strip()
        if not task or not self.llm:
            return
        self.entry.delete(0, tk.END)

        if self.running:
            self.steer_queue.put(task)
            self.set_status(f"Umsteuern: {task[:36]}")
            self.log(f"[LIVE-UPDATE] {task}")
            return

        self.stop_event.clear()
        self.running = True
        self.overlay.clear()
        self.log(f"--- Neue Aufgabe: {task} ---")
        threading.Thread(target=self.run_loop, args=(task,), daemon=True).start()

    def ask_safety(self, cmd: str) -> bool:
        res = {"ok": False}
        ev = threading.Event()
        self.root.after(0, lambda: (res.update(ok=messagebox.askyesno("Sicherheitsabfrage", f"Befehl ausführen?\n\n{cmd}", parent=self.root)), ev.set()))
        ev.wait()
        return res["ok"]

    def _run_overlay(self, fn):
        ev = threading.Event()
        self.root.after(0, lambda: (fn(), ev.set()))
        ev.wait()

    def run_loop(self, initial_task: str):
        win_title = get_active_window_title()
        app_name = extract_app_name(win_title)
        mem_block = self.memory.get_relevant_prompt(win_title)
        if mem_block:
            self.log(f"Gedächtnis geladen für '{app_name}'.")

        messages = [{
            "role": "user",
            "content": f"Aktives Fenster: {win_title} (Programm: {app_name})\nAufgabe: {initial_task}"
        }]
        step = 0

        while not self.stop_event.is_set():
            while not self.steer_queue.empty():
                steer = self.steer_queue.get()
                messages.append({"role": "user", "content": f"[LIVE-UPDATE vom Nutzer]: {steer}"})

            step += 1
            frame = self.stream.get_latest() if (self.llm and self.llm.supports_vision) else None
            self.set_status(f"Arbeite… (Schritt {step})")

            win_now = get_active_window_title()
            sys_prompt = SYSTEM_PROMPT + self.memory.get_relevant_prompt(win_now)

            try:
                raw = self.llm.chat(sys_prompt, messages, image_b64=frame)
                data = extract_json(raw)
            except Exception as e:
                err = format_error(e)
                self.set_status(f"Fehler: {err[:48]}")
                self.log(f"FEHLER in Schritt {step}: {err}")
                break

            status = data.get("status", "Arbeite…")
            action = data.get("action", "")
            args = data.get("args", {})
            self.set_status(status)
            self.log(f"[{step}] {status} -> {action} {args}")

            if action == "finish":
                summary = args.get("summary", "").strip()
                if summary:
                    self._run_overlay(lambda: self.overlay.draw_text(40, 140, summary[:220]))
                    try:
                        pyperclip.copy(summary)
                    except Exception:
                        pass
                self.set_status(f"Fertig · {summary[:42]}" if summary else "Fertig.")
                self.log(f"FERTIG: {summary}")
                break

            if action == "learn_tip":
                target_app = args.get("app", app_name) or app_name
                tip_text = args.get("tip", "")
                self.memory.add_tip(target_app, tip_text)
                obs = f"MERKE DIR GESPEICHERT für [{target_app}]: {tip_text}"
                self.log(f"🧠 {obs}")
            elif action == "click":
                obs = gui_click(args.get("x", 0), args.get("y", 0), self.mouse_speed)
            elif action == "move":
                obs = gui_move(args.get("x", 0), args.get("y", 0), self.mouse_speed)
            elif action == "type":
                obs = gui_type(args.get("text", ""), args.get("press_enter", False))
            elif action == "hotkey":
                obs = gui_hotkey(args.get("keys", []))
            elif action == "scroll":
                obs = gui_scroll(args.get("direction", "down"), args.get("amount", 6))
            elif action == "open_app":
                obs = gui_open(args.get("app_name", ""))
            elif action == "read_browser_tab":
                obs = read_active_browser_tab()
            elif action == "shell":
                cmd = args.get("command", "")
                obs = "ABGELEHNT." if (is_dangerous(cmd) and not self.ask_safety(cmd)) else run_shell(cmd)
            elif action == "fetch_url":
                obs = fetch_webpage(args.get("url", ""))
            elif action == "overlay_circle":
                self._run_overlay(lambda: self.overlay.draw_circle(
                    args.get("x", 500), args.get("y", 400), args.get("r", 38),
                    args.get("color", ACCENT), args.get("label", "")
                ))
                obs = "Kreis auf Overlay gezeichnet."
            elif action == "overlay_rect":
                self._run_overlay(lambda: self.overlay.draw_rect(
                    args.get("x1", 100), args.get("y1", 100), args.get("x2", 300), args.get("y2", 200),
                    args.get("color", GREEN), args.get("label", "")
                ))
                obs = "Rahmen auf Overlay gezeichnet."
            elif action == "overlay_text":
                self._run_overlay(lambda: self.overlay.draw_text(
                    args.get("x", 40), args.get("y", 140),
                    args.get("text", ""), args.get("color", TEXT)
                ))
                obs = "Text auf Overlay angezeigt."
            elif action == "clear_overlay":
                self._run_overlay(self.overlay.clear)
                obs = "Overlay geleert."
            else:
                obs = f"Unbekannte Aktion: {action}"

            self.log(f"    Beobachtung: {obs[:240]}")
            messages.append({"role": "assistant", "content": raw})
            messages.append({"role": "user", "content": f"Ergebnis: {obs}"})

        self.running = False


if __name__ == "__main__":
    root = tk.Tk()
    app = SkydiveApp(root)
    root.mainloop()
