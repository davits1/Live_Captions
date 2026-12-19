# 🩺 Live Captions (Loopback) — Real-Time Subtitles for Interpreters & Video Content

[![Windows 10/11](https://img.shields.io/badge/OS-Windows%2010%20%7C%2011-0078D6?logo=windows)](https://microsoft.com)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%20%7C%203.11-3776AB?logo=python)](https://python.org)
[![PyTorch CUDA](https://img.shields.io/badge/PyTorch-CUDA%2012.1%20%7C%20CPU-EE4C2C?logo=pytorch)](https://pytorch.org)
[![faster-whisper](https://img.shields.io/badge/AI-faster--whisper-blue)](https://github.com/SYSTRAN/faster-whisper)

[**Leer esta guía en Español (README.md)**](README.md)

A lightweight, high-performance Windows desktop application that captures system output audio (**WASAPI Loopback**), processes it **100% locally** in real time with **Silero VAD** and **faster-whisper** (`large-v3-turbo` with `float16` CUDA GPU acceleration or CPU fallback), and renders subtitles in a minimalist floating overlay that **never steals keyboard focus** while you interpret, type, or take notes.

---

## 🌟 Key Features

* 🔒 **100% Offline & Private (HIPAA-friendly)**: Audio and text never leave your PC. No cloud APIs, no subscriptions.
* 🔀 **Two Independent Usage Modes (`🩺 Interpretación` vs `🎬 Videos`)**:
  * A **startup mode selector** appears before loading the GPU model (shortcuts: **`[1]`** Interpretación, **`[2]`** Videos, **`Enter`** for default, **`Esc`** to exit).
  * Each mode saves its **own separate** window size and position, column layout, languages, Whisper task, medical prompt toggle, theme, font, opacity, and notes window settings.
  * **Hot mode switching** directly from the top bar lets you switch profiles without restarting the app or reloading Whisper in VRAM.
  * Watch Japanese YouTube/Twitch streams in *Videos* mode without ever overwriting your work setup in *Interpretación*.
* 🌐 **Switchable Layouts (Dual-Pane or Single-Column)**:
  * **Dual-Pane Bilingual Mode**: Automatic language-based routing between two columns with a **configurable language pair** (15 quick-select languages in dropdowns, defaulting to EN/ES for Doctor & Patient; supports Whisper's 99+ languages).
  * **Single-Column Universal Mode**: Clean continuous stream for YouTube, Twitch, webinars, lectures, podcasts, or movies.
  * **Smart Auto-Scroll**: Scrolling up preserves your reading position and displays a floating **`⬇ Ir al final`** button to jump back to live output.
* 📝 **Minimalist Companion Notes Window (RAM-only / HIPAA)**:
  * Distraction-free plain-text scratchpad: **no title bar and no toolbar**, just a thin top grip strip (`⋯`) for dragging.
  * **3 placement modes**: **Docked Left** (default), **Docked Right**, or **Independent Floating**.
  * When docked, it matches the main overlay height automatically, **dragging either window moves both together**, and its outer edge can be dragged to resize width.
  * When floating, it moves and resizes independently with a bottom-right size grip and remembers its own geometry.
  * **Privacy by design**: Note text lives **exclusively in RAM** and is wiped automatically on exit (never written to disk). Pressing `🗑️ Clear` on the main captions window **does not erase your notes**.
  * Quick zoom with **`Ctrl + mouse wheel`** (`9–36 pt`) and a right-click context menu to switch placement, clear, or hide.
* 🌍 **On-Demand Offline Contextual Translation (`🌐 Trad.`)**:
  * Powered by **Argos Translate** with **lazy loading**: uses **0 MB** of extra RAM/VRAM until you turn it on.
  * Turn accumulator with live draft updates that finalize smoothly when a speaker finishes, independent translation font size, and per-direction copy buttons.
  * Download language packs directly inside **Settings** or via [`setup_translator.py`](setup_translator.py).
  * Also supports Whisper's native **`translate`** task (e.g., transcribing foreign audio directly into English).
* 🎨 **6 Visual Themes + 100% Opaque Mode**:
  * **Cyberpunk Neon**, **Windows 98 Classic**, **Matrix Hacker**, **Midnight Navy**, **Dracula Synthwave**, and **High-Contrast Light**.
  * The companion Notes window automatically follows the active theme and opacity.
  * **`⬛ Opaque`** toggle switches between a fully solid background and translucent overlay mode.
* 🩺 **Per-Mode Medical Initial Prompt**:
  * Editable clinical vocabulary and medication glossary that you can **toggle on or off per mode without erasing it** (enabled in *Interpretación*, disabled by default in *Videos*).
* ⌨️ **No Focus Stealing & Reliable Clipboard**:
  * Keeps keyboard focus inside your EHR, CRM, Word document, or browser while subtitles update.
  * Uses native Win32 clipboard APIs for reliable copying and performs a clean shutdown that immediately releases GPU VRAM.

---

## 🖥️ System Requirements

* **Operating System**: Windows 10 or Windows 11 (64-bit).
* **Hardware**:
  * **Recommended**: NVIDIA GeForce GPU (RTX 3060, RTX 2060, or newer with 6 GB+ VRAM) for ultra-fast, low-latency transcription.
  * **Minimum (CPU mode)**: Any modern Intel Core i5/i7 or AMD Ryzen CPU. *(Tip: Select `small` or `base` in Settings for smoother CPU performance).*

---

## 🛠️ Step-by-Step Setup

### Step 1: Install Python

If you already have Python **3.10** or **3.11**, skip to Step 2.

1. Download Python from [python.org](https://www.python.org/downloads/release/python-3119/) (**Windows installer 64-bit**).
2. Run the installer.
3. ⚠️ **CRITICAL STEP**: On the first screen, check:
   ```text
   [X] Add python.exe to PATH
   ```
4. Click **Install Now** and wait for it to finish.

### Step 2: Install Dependencies (1-Click Installer)

1. Double-click **[`install.bat`](install.bat)**.
2. Choose your hardware:
   * **`[1]` NVIDIA Graphics Card (RTX / GTX)** — Recommended (fast CUDA GPU mode).
   * **`[2]` Standard CPU / Intel / AMD** — CPU fallback mode.
3. Wait until **`[SUCCESS]`** appears and close the window.

> **Manual CLI Install (Advanced Users)**:
> ```bash
> # NVIDIA GPU (CUDA 12.1):
> pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
> pip install -r requirements.txt
>
> # CPU only:
> pip install torch torchaudio
> pip install -r requirements.txt
> ```

### Step 3 (Optional): Offline Translation Language Packs

To use the **`🌐 Trad.`** contextual translation panel, install **Argos Translate** packs from **`⚙️ Settings` → `🎧 Audio y Motor`** or by running [`setup_translator.py`](setup_translator.py):

```bash
# Default EN <-> ES packs:
python setup_translator.py

# Additional languages (e.g. Japanese and French):
python setup_translator.py ja fr
```

---

## 🚀 How to Run & CLI Options

### 1. Normal Mode (Recommended — No Console Window)
Double-click **[`start_captions.bat`](start_captions.bat)**.
The startup mode selector (**Interpretación** / **Videos**) opens first, followed by the floating overlay with no terminal window behind it.

### 2. Debug Mode (With Console & Live Logs)
Double-click **[`start_debug.bat`](start_debug.bat)** to see real-time telemetry, detected language, latency metrics, and audio diagnostics.

### 3. Command-Line Flags (`main.py`)
You can also launch directly into a mode or inspect devices from the terminal (handy for custom desktop shortcuts):

```bash
# Launch directly into Interpretation mode (skips startup selector)
python main.py --mode interpretation   # alias: work

# Launch directly into Videos mode (skips startup selector)
python main.py --mode videos           # alias: media

# Enable verbose console debug logging
python main.py --debug

# List available loopback audio devices and exit
python main.py --list_devices
```

> ⏳ **First-Run Notice**: On first launch, Whisper automatically downloads the `large-v3-turbo` model (~1.6 GB) once. Subsequent launches start immediately.

---

## 🎧 Setting Up Audio (Zoom, Teams, Meet, YouTube, Twitch)

The app captures **WASAPI Loopback** (whatever audio plays through your Windows speakers or headphones).

1. Put on your headphones and join your call (Zoom, Teams, Google Meet) or open a video/stream (YouTube, Twitch).
2. Make sure the app/browser **audio output device** matches your Windows playback device (e.g. *Logi USB Headset*).
3. Launch Live Captions and select **Interpretación** or **Videos**.
4. As soon as audio plays, captions appear in real time.

---

## 🎛️ Floating Controls Guide

| Control | Action |
| :--- | :--- |
| **Mode Switcher (`🩺 Interpretación ▾` / `🎬 Videos ▾`)** | Switches profiles instantly **without restarting Whisper**. |
| **`▶ Start` / `⏹ Stop`** | Starts or pauses audio capture and transcription. |
| **`A-` / `A+`** | Decreases or increases original subtitle font size on the fly. |
| **`📝` (Notes)** | **Left-click**: show/hide the minimalist notes window. **Right-click**: dock left, dock right, or floating mode. |
| **`🌐 Trad.`** | Toggles on-demand offline contextual translation (frees memory when turned off). |
| **`⬛ Opaque`** | Switches between a 100% solid background and translucent mode. |
| **`Theme`** | Quick menu to switch between all 6 visual themes. |
| **`⚙️ Settings`** | Opens the full settings dialog (scoped to the active mode). |
| **`📋 Copy EN` / `ES` / `Dialogue`** | Copies left pane, right pane, or full ordered dialogue (shows **`Copy All`** in single-column mode). |
| **`🗑️ Clear`** | Clears transcript (and translation) history without touching your notes. |
| **`✕`** | Closes the app, wipes RAM-only notes, and releases GPU VRAM. |
| **Move / Resize** | Drag the top bar (or the notes `⋯` strip) to move; resize via the bottom-right corner (or the outer edge of docked notes). |

---

## ⚙️ Settings Panel (`⚙️ Settings`)

The dialog indicates which mode you are editing and is organized into **4 tabs**:

1. **View & Text**: Dual-Pane (with configurable left/right language dropdowns) or Single-Column mode, font family, separate subtitle and translation font sizes, line spacing, text colors, and live preview.
2. **Appearance**: Theme selector, 100% opaque mode, translucency level, and **Quick Notes Panel** settings (enable/disable for this mode, docked/floating placement, and notes font size).
3. **Audio & Engine**: Quick usage presets, Loopback audio device, Whisper model (`large-v3-turbo`, `medium`, `small`, `base`), input language (auto or fixed), task (`transcribe` or `translate`), medical prompt toggle & editor, translation target language, and Argos language pack downloader.
4. **Logs**: In-app real-time log viewer for troubleshooting.

* **`Restore Defaults`** resets **only the active mode**, leaving your other saved profile untouched.

---

## ❓ FAQ & Troubleshooting

### Q1: "Windows says 'python is not recognized as an internal or external command'"
`Add python.exe to PATH` was not checked during installation. Re-run the Python installer, select **Modify**, and enable the PATH option.

### Q2: "Status says Listening, but nothing is being transcribed"
1. Verify audio is actually playing through your headphones/speakers.
2. Open **`⚙️ Settings` → Audio & Engine** and select the exact output device (or inspect devices via `python main.py --list_devices`).
3. If the speaker's audio is very quiet, increase the volume in Zoom/Teams/browser so Silero VAD detects speech.

### Q3: "It lags or uses too much CPU"
Without an NVIDIA GPU, switch the model from `large-v3-turbo` to `small` or `base` and set Device to `cpu` in **`⚙️ Settings`**.

### Q4: "How do I watch Japanese/foreign videos without messing up my work setup?"
Select **`🎬 Videos` (`[2]`)** on launch. It keeps the medical prompt off and stores its own position, size, language (e.g., Japanese or auto), and theme while leaving **`🩺 Interpretación`** untouched.

### Q5: "Where are my notes saved?"
**Nowhere on disk.** Notes exist solely in RAM for privacy and HIPAA compliance, and are cleared when the application closes.

---

## 📄 License & Credits

Built with [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [Silero VAD](https://github.com/snakers4/silero-vad), [SoundCard](https://github.com/bastibe/SoundCard), [Argos Translate](https://github.com/argosopentech/argostranslate), and [PyQt6](https://www.riverbankcomputing.com/software/pyqt/).
Designed for medical and conference interpreters, as well as anyone who needs fast, private, real-time subtitles.
