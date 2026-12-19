# QuickShot v19 — Skydive Edition (Desktop & Browser AI Agent)

**Projektkontext:** DaiL Xmas Hackathon (19. Dezember 2026) · Solo-Projekt  
**Plattform:** Windows 10 / 11 · Python 3.10+  
**Architektur:** Schlankes Custom-ReAct-Framework (1:1 inspiriert von OpenAI Skydive)

---

## 1. Was ist QuickShot?

**QuickShot** ist ein eigenständiger, leichtgewichtiger **Computer Use Agent** für Windows, der sich wie ein ausgereiftes Desktop-Produkt anfühlt – kein Entwickler-Skript im Terminal, sondern ein schnelles, visuelles Werkzeug für den Alltag.

* **Live-Desktop-Stream:** Ein Hintergrund-Thread streamt kontinuierlich aktuelle Bildschirm-Frames in den Arbeitsspeicher (`screen_stream.py`).
* **Transparentes Click-Through-Overlay:** QuickShot kann Kreise, Rahmen und Text-Hinweise direkt über jede Desktop-App zeichnen (`overlay.py`), während Mausklicks einfach durch das Overlay hindurchgehen.
* **Schwebende Steuer-Kapsel:** Bleibt ruhig und dezent oben mittig auf dem Bildschirm (per Maus verschiebbar) und ist über die Windows-Taskleiste jederzeit erreichbar.
* **Interrupt & Steer:** Während der Agent arbeitet, kannst du ihm live neue Anweisungen eintippen oder per **`F8`** einsprechen, um ihn sofort umzusteuern.
* **Dauerhaftes Lern-Gedächtnis (`memory.py`):** QuickShot erkennt automatisch das aktive Programm (z. B. *Google Chrome*, *Excel*, *VS Code*) und merkt sich deine Korrekturen und Klick-Tipps dauerhaft in `memory.json`.
* **Live-Log-Toggle:** Ein Klick auf **`Logs`** klappt ein ruhiges, dunkles Live-Protokoll (inkl. Zeitstempel, *Kopieren* & *Leeren*) direkt unter der Kapsel auf.

---

## 2. Vision, Denkansatz & Entstehungsprozess (v1 – v19)

Der Weg von einem einfachen Skript bis zu **QuickShot v19** verlief in klaren, testgetriebenen Iterationen:

* **Intuitivität vor Technik:** Keine Kommandozeilen-Hürden bei Installation (`install_and_start.bat`) oder API-Key-Einrichtung.
* **Von Kosten-Optimierung zu Erfolg & Geschwindigkeit:** Anfangs war die Idee ein rein sparsamer Hybrid-Ansatz (erst Shell/Text, nur im Notfall GUI). In der Praxis zeigte sich jedoch: Zögern durch zu starkes Kosten-Abwägen führt zu Umwegen und Endlosschleifen. Ab **v13** wurde bewusst auf **Erfolg und Geschwindigkeit** umgestellt.
* **Architektur-Wechsel auf OpenAI Skydive (ab v16):** Statt ständig Fenster auf- und zuzuklappen und auf einzelne Screenshots zu warten, wurde die gesamte Engine neu auf einen kontinuierlichen Background-Stream, Click-Through-Overlays und eine schwebende Kapsel aufgebaut.

### Versions-Chronik

| Version | Problem / Auslöser | Lösung & Meilenstein |
| :--- | :--- | :--- |
| **v1 – v7** | Unhandliches Terminal-Setup; API-Keys (z. B. DeepSeek mit `sk-...`) wurden fälschlich an OpenAI geschickt (`401`). | Grafischer Setup-Dialog mit maskiertem Key-Feld (`****`), *Zeigen/Verstecken*-Toggle und `BASE_URL`/Modell-Unterstützung. |
| **v8** | `Connection error.` bei DeepSeek (fehlendes `/v1` und ungenaue Fehlerausgabe). | **Anbieter-Dropdown** (`OpenAI`, `Claude`, `Gemini`, `OpenRouter`, `DeepSeek`, `Groq`, `Ollama`) mit Presets + **`Testen`**-Button mit exakter Fehlerursache. |
| **v9** | Offene Browser-Quizzes hinter Logins waren unsichtbar. | Neues Tool **`read_browser_tab`**: liest URL & Text über die Zwischenablage aus (ohne Vision-Tokens). |
| **v10 – v11** | Künstliches Schritt-Limit brach Aufgaben ab; `Strg+Enter` Push-to-Talk war buggy; `iframes` wurden nur teilweise erfasst. | Aufhebung des Schritt-Limits, **Toggle-Spracheingabe (`F8` / 🎙)** mit Overlay und Multi-Fokus-Tab-Reading. |
| **v12 – v13** | UI wirkte zu „selbstgebaut“; Fenster flackerte; Agent verfing sich in Suchleisten (`Strg+F`). | **Apple-inspiriertes Dark-UI**, leiser Start via `pythonw`, Entfernen von `gui_find_text`, Fokus auf **Erfolg & Geschwindigkeit**. |
| **v14 – v15** | Separater Planner-Schritt und Vorab-Textkopieren dauerten zu lange. | Direkte Ausführung + blitzschneller komprimierter Screenshot-Check (~50 ms) für Vision-Modelle; Text-Turbo für Text-Modelle. |
| **v16 (Skydive)** | Grundlegender Umbruch für echte Echtzeit-Steuerung. | **Kompletter Rewrite**: `LiveScreenStream`, Click-Through-`ScreenOverlay`, schwebende Kapsel, `Interrupt & Steer`, Mausgeschwindigkeit & Doppel-`ESC`. |
| **v17** | Logs waren versteckt; rahmenlose Kapsel fehlte in der Taskleiste. | Klappbarer **`Logs`**-Drawer direkt in der Kapsel + Erzwingen des Taskleisten-Symbols via Windows-API (`WS_EX_APPWINDOW`). |
| **v18** | Agent sollte aus Nutzer-Korrekturen für einzelne Programme lernen. | Neues **`memory.py`-Modul (`memory.json`)** mit `learn_tip`-Aktion, automatischer Fenster-Erkennung & **Gedächtnis-Manager UI**. |
| **v19 (Final)** | Saubere, sofort einreichbare GitHub-Repository-Version. | Komplett überarbeitete, einheitliche Gesamtdokumentation (v1–v19) & API-Key-freies Repo-Paket. |

---

## 3. So denkt und arbeitet der Agent (Framework & ReAct-Loop)

QuickShot nutzt bewusst **kein schweres Drittanbieter-Framework** wie LangChain, CrewAI oder AutoGen. Stattdessen basiert es auf einem **schlanken, maßgeschneiderten ReAct-Loop (*Reason → Act → Observe*)** in reinem Python. Das hält das System schnell, leicht zu debuggen und frei von Dependency-Konflikten.

### Der Ablauf pro Aufgabe

```text
[Eingabe per Text oder Sprache (F8)]
                  ↓
    1. Aktives Fenster & Gedächtnis laden (`memory.py`)
                  ↓
┌──→ 2. Live-Frame (`screen_stream.py`) & Steer-Queue prüfen
│                 ↓
│    3. LLM entscheidet (`llm.py`) -> exakt 1 JSON-Befehl
│                 ↓
│    4. Action Dispatcher (`main.py`) führt Tool aus (`tools.py` / `overlay.py` / `memory.py`)
│                 ↓
│    5. Observation (Ergebnis) wird geloggt & zurück ans LLM geschickt
└─────────────────┘
                  ↓
  (Bei action == "finish": Antwort aufs Overlay + Zwischenablage)
```

### Kommunikations-Protokoll (Structured JSON)
Der `SYSTEM_PROMPT` zwingt das Sprachmodell, bei jedem Schritt **ausschließlich ein JSON-Objekt** zurückzugeben:

```json
{
  "status": "Kurzer Live-Status für die Kapsel",
  "action": "click | overlay_circle | learn_tip | read_browser_tab | shell | finish | ...",
  "args": { }
}
```

Erst wenn `"action": "finish"` zurückkommt, endet die Schleife und `args.summary` wird angezeigt und in die Zwischenablage kopiert.

---

## 4. Architektur, Module & Funktions-Mapping

Das Projekt besteht aus **7 klar getrennten Dateien**:

| Datei | Verantwortlichkeit | Zentrale Klassen / Funktionen |
| :--- | :--- | :--- |
| **`main.py`** | **Orchestrator, UI & Threading** | `SkydiveApp` (schwebende Kapsel, Log-Drawer, Hotkeys, `run_loop`), `SettingsDialog` (Setup & Maus-Speed), `MemoryDialog` (Gedächtnis-UI), `show_in_windows_taskbar()` (`WS_EX_APPWINDOW`). |
| **`llm.py`** | **Einheitlicher KI-Adapter** | `LLMClient` (`chat()` für OpenAI-kompatible APIs & Anthropic inkl. Vision-Payload), `PROVIDER_PRESETS`, `save_settings()`, `get_mouse_speed()`, `test_connection()`. |
| **`screen_stream.py`** | **Live-Desktop-Stream** | `LiveScreenStream`: Hintergrund-Thread (`1.5 FPS`, max. `1280px` JPEG), der über `get_latest()` verzögerungsfrei das aktuelle Bild liefert. |
| **`overlay.py`** | **Click-Through-Overlay** | `ScreenOverlay`: Vollbild-`Canvas` mit Windows-Styles `WS_EX_LAYERED \| WS_EX_TRANSPARENT`. Funktionen: `draw_circle()`, `draw_rect()`, `draw_text()`, `clear()`. |
| **`memory.py`** | **Lern-Gedächtnis** | `AppMemory` (`memory.json`, `add_tip()`, `delete_tip()`, `get_relevant_prompt()`), `get_active_window_title()`, `extract_app_name()`. |
| **`tools.py`** | **Aktionen & Automation** | `run_shell()` (inkl. Regex-Safety-Filter `is_dangerous()`), `fetch_webpage()`, `read_active_browser_tab()`, `gui_click()`, `gui_move()`, `gui_type()`, `gui_hotkey()`, `gui_scroll()`, `gui_open()`. |
| **`voice.py`** | **Spracheingabe (Toggle)** | `VoiceRecorder`: nimmt über `sounddevice` PCM-Audio auf (`start()`), verpackt es im RAM als WAV (`stop_and_transcribe()`) und nutzt Google Speech Recognition (`de-DE`). |

---

## 5. Verwendete Bibliotheken (Imports) & ihr Zweck

### Externe Pakete (`requirements.txt`)
* **`openai` & `anthropic`:** Offizielle SDKs für OpenAI, DeepSeek, Gemini, OpenRouter, Groq, Ollama und Claude.
* **`python-dotenv`:** Sicheres Laden und Speichern der lokalen `.env`-Datei (API-Key, Anbieter, Mausgeschwindigkeit).
* **`pyautogui`:** Mausbewegungen, Klicks, Scrollen, Hotkeys und Desktop-Screenshots.
* **`pillow` (`PIL.Image`):** Schnelles Verkleinern und JPEG-Komprimieren der Live-Frames.
* **`pyperclip`:** Zuverlässiges Einfügen von Text (`Strg+V`) und Auslesen aktiver Browser-Tabs.
* **`keyboard`:** Globale Hotkeys (`Strg+Shift+Space`, `F8`, Doppel-`ESC`), auch wenn QuickShot nicht im Fokus ist.
* **`requests` & `beautifulsoup4`:** Direktes Abrufen und Bereinigen öffentlicher Webseiten (`fetch_url`).
* **`sounddevice` & `numpy`:** Latenzarme Mikrofonaufnahme im Hintergrund-Thread.
* **`SpeechRecognition`:** Umwandlung des aufgenommenen Audiostreams in Text.

### Python-Standardbibliothek & Windows-API
* **`tkinter` / `ttk` / `scrolledtext` / `messagebox`:** UI-Kapsel, Click-Through-Overlay, Log-Drawer, Einstellungs- und Gedächtnis-Dialoge sowie Sicherheitsabfragen.
* **`ctypes` (`windll.user32`):** Windows-API-Aufrufe für Klick-Durchlässigkeit (`WS_EX_LAYERED | WS_EX_TRANSPARENT`), Taskleisten-Sichtbarkeit (`WS_EX_APPWINDOW`) und Erkennung des aktiven Fensters (`GetForegroundWindow`).
* **`threading` & `queue`:** Trennung von UI-Thread und Agenten-Loop (kein Einfrieren) + thread-sicheres Live-Umsteuern (`steer_queue`) und Kill-Switch (`stop_event`).

---

## 6. Sicherheits- & Stabilitätskonzepte
* **Keine API-Keys im Repository:** `.env` und `memory.json` sind über `.gitignore` ausgeschlossen.
* **Safety Gate (`is_dangerous`):** Destruktive Shell-Befehle (`del`, `rmdir`, `rm`, `format`, `shutdown`, `reg delete`, `taskkill`) werden per Regex abgefangen und erfordern eine explizite Bestätigung per Popup.
* **Doppel-`ESC` Kill-Switch & PyAutoGUI-Failsafe:** Zweimaliges kurzes Drücken von `ESC` bricht den Agenten sofort ab und leert das Overlay; `pyautogui.FAILSAFE = True` bleibt aktiv.
* **Thread-Sicherheit:** Alle UI-Updates aus dem Worker-Thread laufen über `self.root.after(0, ...)` im Tkinter-Main-Thread.

---

## 7. Installation & Start (Windows)

1. Repository herunterladen oder klonen (`QuickShot_v19`).
2. Doppelklick auf **`install_and_start.bat`**.
3. Über **`⚙`** deinen Anbieter wählen (**OpenAI**, **Claude**, **Gemini**, **OpenRouter** für volles Live-Video + Overlay, oder **DeepSeek** für schnellen Text-/Browser-Modus), API-Key einfügen, kurz **Testen** → **Speichern**.

## 8. Shortcuts
* **`Strg + Shift + Space`**: Skydive-Kapsel ein-/ausblenden
* **`F8`**: Spracheingabe Start / Stopp & direkt ausführen
* **`Enter`**: Aufgabe senden (auch **während** der Agent läuft zum Umsteuern & Korrigieren!)
* **`ESC` (2x kurz)**: Sofort-Stopp & Overlay leeren
