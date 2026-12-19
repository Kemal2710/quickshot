import subprocess
import requests
from bs4 import BeautifulSoup
import pyautogui
import pyperclip
import time
import re

pyautogui.FAILSAFE = True

DANGEROUS_PATTERNS = [
    r"\bdel\b", r"\berase\b", r"\brmdir\b", r"\brd\b", r"\brm\b",
    r"remove-item", r"\bformat\b", r"\bshutdown\b", r"\breboot\b",
    r"reg\s+delete", r"taskkill"
]

def is_dangerous(command: str) -> bool:
    cmd_low = command.lower()
    return any(re.search(pat, cmd_low) for pat in DANGEROUS_PATTERNS)

def run_shell(command: str, timeout: int = 30) -> str:
    try:
        result = subprocess.run(
            command, shell=True, capture_output=True, text=True,
            timeout=timeout, encoding="utf-8", errors="replace"
        )
        out = (result.stdout or "").strip()
        err = (result.stderr or "").strip()
        combined = f"EXIT_CODE={result.returncode}\n"
        if out:
            combined += f"STDOUT:\n{out[:4000]}\n"
        if err:
            combined += f"STDERR:\n{err[:1500]}\n"
        return combined.strip()
    except subprocess.TimeoutExpired:
        return "ERROR: Timeout."
    except Exception as e:
        return f"ERROR: {e}"

def fetch_webpage(url: str) -> str:
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        for tag in soup(["script", "style", "noscript"]):
            tag.decompose()
        return " ".join(soup.get_text(separator=" ").split())[:10000] or "Leere Seite."
    except Exception as e:
        return f"ERROR: {e}"

def read_active_browser_tab() -> str:
    try:
        old_clip = ""
        try:
            old_clip = pyperclip.paste()
        except Exception:
            pass
        sw, sh = pyautogui.size()
        pyperclip.copy("")
        pyautogui.click(int(sw * 0.45), int(sh * 0.50))
        time.sleep(0.08)
        pyautogui.hotkey("ctrl", "a")
        time.sleep(0.08)
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.18)
        text = (pyperclip.paste() or "").strip()

        pyperclip.copy("")
        pyautogui.hotkey("ctrl", "l")
        time.sleep(0.08)
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.12)
        url = (pyperclip.paste() or "").strip()
        pyautogui.press("esc")
        pyautogui.click(int(sw * 0.45), int(sh * 0.50))
        try:
            pyperclip.copy(old_clip)
        except Exception:
            pass
        if not text and not url:
            return "ERROR: Kein Text lesbar."
        return (f"URL: {url}\n\n" if url else "") + f"TEXT:\n{text[:15000]}"
    except Exception as e:
        return f"ERROR: {e}"

def gui_move(x: int, y: int, duration: float = 0.25) -> str:
    try:
        pyautogui.moveTo(int(x), int(y), duration=duration)
        return f"Maus -> ({x}, {y})"
    except Exception as e:
        return f"ERROR: {e}"

def gui_click(x: int, y: int, duration: float = 0.25) -> str:
    try:
        pyautogui.moveTo(int(x), int(y), duration=duration)
        pyautogui.click()
        time.sleep(0.15)
        return f"Klick ({x}, {y})"
    except Exception as e:
        return f"ERROR: {e}"

def gui_type(text: str, press_enter: bool = False) -> str:
    try:
        pyperclip.copy(text)
        pyautogui.hotkey("ctrl", "v")
        time.sleep(0.1)
        if press_enter:
            pyautogui.press("enter")
        return "Text eingegeben."
    except Exception as e:
        return f"ERROR: {e}"

def gui_hotkey(keys: list) -> str:
    try:
        pyautogui.hotkey(*[str(k).lower() for k in keys])
        time.sleep(0.15)
        return f"Shortcut {'+'.join(keys)}"
    except Exception as e:
        return f"ERROR: {e}"

def gui_scroll(direction: str = "down", amount: int = 6) -> str:
    try:
        clicks = -abs(int(amount)) * 120 if direction.lower() == "down" else abs(int(amount)) * 120
        sw, sh = pyautogui.size()
        pyautogui.moveTo(int(sw * 0.45), int(sh * 0.50), duration=0.1)
        pyautogui.scroll(clicks)
        time.sleep(0.2)
        return f"Scroll ({direction})"
    except Exception as e:
        return f"ERROR: {e}"

def gui_open(app_name: str) -> str:
    try:
        pyautogui.press("win")
        time.sleep(0.35)
        pyautogui.write(app_name, interval=0.03)
        time.sleep(0.25)
        pyautogui.press("enter")
        time.sleep(1.1)
        return f"App '{app_name}' geöffnet"
    except Exception as e:
        return f"ERROR: {e}"
