# 🎙 Meeting Assistant — Stealth AI Overlay

A production-grade, **screen-share-invisible** AI meeting assistant that listens to your meetings, transcribes speech, and displays real-time AI responses only visible to you — never captured by screen recording or OBS.

---

## ✨ Features

| Feature | Description |
|---|---|
| 🕵️ **Stealth Window** | Excluded from all screen capture at the OS level |
| 🎤 **Persistent Mode** | Toggle continuous listening — AI responds to every question |
| ⚡ **One-Shot Mode** | Single question → one response → resets to idle |
| 👤 **PDF Personas** | Drop your resume/portfolio into `personas/` for context-aware responses |
| 🎨 **Dark Glass UI** | Adjustable opacity (10–100%), always-on-top, draggable |
| ⌨️ **Global Hotkeys** | `Ctrl+Shift+H` to hide/show instantly |
| 💾 **100% Local Data** | Only Gemini API calls leave your machine |

---

## 🚀 Quick Start

### 1. Install Dependencies

```bash
cd /Users/priyanshu/Projects/Meeting_asistant

# Create a virtual environment (recommended)
python3 -m venv .venv
source .venv/bin/activate   # macOS/Linux
# .venv\Scripts\activate    # Windows

# Install all dependencies
pip install -r requirements.txt
```

### 2. Set Your Gemini API Key

**Option A** — Settings UI (recommended):
1. Launch the app: `python main.py`
2. Click **⚙ Settings** → **General** tab → paste your API key

**Option B** — `.env` file:
```bash
cp .env.example .env
# Edit .env and add:
GEMINI_API_KEY=AIzaSy...your_key_here
```

Get your key at: [Google AI Studio](https://aistudio.google.com/app/apikey)

### 3. Launch

```bash
python main.py
```

---

## 🔐 Stealth Screen Exclusion

The app uses OS-level APIs to hide itself from all screen capture:

| Platform | API Used | Effect |
|---|---|---|
| **macOS** | `NSWindowSharingNone` (via PyObjC) | Invisible to QuickTime, OBS, Zoom screen share, Google Meet |
| **Windows** | `SetWindowDisplayAffinity(WDA_EXCLUDEFROMCAPTURE)` | Invisible to OBS, Teams, Zoom, all capture tools |

> **macOS note:** Grant **Accessibility** access in *System Preferences → Privacy & Security → Accessibility* for global hotkeys to work.

---

## 🎤 Audio Setup

### Microphone (default)
Works out of the box — the app captures your microphone input.

### System Audio (to hear meeting participants too)
macOS does not allow direct system audio capture. Install a virtual audio driver:
- **[BlackHole 2ch](https://existential.audio/blackhole/)** (free) — set as your system output + create a Multi-Output Device in Audio MIDI Setup
- **[Loopback](https://rogueamoeba.com/loopback/)** (paid) — more user friendly

Then in **Settings → Audio**, select your BlackHole/Loopback device.

---

## 👤 PDF Persona Setup

1. Drop `.pdf` files into the `personas/` folder:
   ```
   personas/
   ├── resume.pdf
   ├── portfolio.pdf
   └── domain_notes.pdf
   ```
2. Open **Settings → Persona** → select the active PDF
3. AI responses will now reflect your background from the PDF

Multiple PDFs: select "None" to use only the system prompt, or select individual PDFs for targeted context.

---

## ⌨️ Hotkeys

| Hotkey | Action |
|---|---|
| `Ctrl+Shift+H` | Show / Hide overlay |
| `Ctrl+Shift+Space` | Trigger One-Shot listen |

Edit hotkeys in `config/config.json` using pynput key format (e.g., `<ctrl>+<shift>+h`).

---

## ⚙️ Settings

Accessible via the **⚙** button in the title bar or the system tray icon.

| Tab | Options |
|---|---|
| **General** | API key, model, opacity, font size, auto-clear timeout |
| **Audio** | Input device, VAD aggressiveness, silence threshold |
| **Persona** | Personas folder, active PDF, content preview |
| **Prompt** | System prompt editor, preset personas (Interview, Consultant, Sales, Expert Witness) |
| **Hotkeys** | View registered hotkeys |

---

## 📁 Project Structure

```
meeting-assistant/
├── main.py                  # App entry point
├── requirements.txt
├── .env.example             # API key template
├── personas/                # ← DROP PDF FILES HERE
│   └── README.txt
├── config/
│   ├── config.json          # User settings (auto-saved)
│   ├── settings.py          # Settings manager
│   └── prompts.py           # Built-in system prompts
├── audio/
│   ├── capture.py           # sounddevice audio capture
│   ├── vad.py               # WebRTC voice activity detection
│   └── transcriber.py       # Speech → text (Gemini / Whisper)
├── gemini/
│   ├── client.py            # Gemini API client + retry logic
│   ├── prompt_builder.py    # Prompt assembly
│   └── pdf_loader.py        # PyMuPDF PDF text extraction
└── ui/
    ├── overlay.py           # Main window (stealth, transparent)
    ├── response_panel.py    # Animated AI response display
    ├── controls.py          # Persistent / One-Shot buttons
    ├── settings_dialog.py   # Settings UI
    └── tray.py              # System tray icon
```

---

## 🔧 Troubleshooting

**App appears in screen recording (macOS)**
→ `pip install pyobjc-framework-Cocoa` and relaunch

**No audio detected**
→ Settings → Audio → select the correct input device
→ Check System Preferences → Privacy → Microphone → grant access

**Gemini API error**
→ Verify your API key is correct and has the Gemini API enabled
→ Check for quota limits at console.cloud.google.com

**Hotkeys not working (macOS)**
→ System Preferences → Privacy & Security → Accessibility → add Terminal/Python

**PyQt6 import error**
→ `pip install PyQt6` or ensure you are in the virtual environment

---

## 📜 License

MIT — for personal use only. Do not use to misrepresent yourself in official assessments.
