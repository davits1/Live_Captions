# 🩺 Live Captions (Loopback) — Real-Time Subtitles for Interpreters & Video Content

[![Windows 10/11](https://img.shields.io/badge/OS-Windows%2010%20%7C%2011-0078D6?logo=windows)](https://microsoft.com)
[![Python 3.10+](https://img.shields.io/badge/Python-3.10%20%7C%203.11-3776AB?logo=python)](https://python.org)
[![PyTorch CUDA](https://img.shields.io/badge/PyTorch-CUDA%2012.1%20%7C%20CPU-EE4C2C?logo=pytorch)](https://pytorch.org)
[![faster-whisper](https://img.shields.io/badge/AI-faster--whisper-blue)](https://github.com/SYSTRAN/faster-whisper)

[**Leer esta guía en Español (README.md)**](README.md)

A lightweight, high-performance desktop application for Windows that captures whatever audio comes out of your computer speakers or headphones (**WASAPI Loopback**), processes it locally in real-time with **Silero VAD** and **faster-whisper** (`large-v3-turbo` with GPU acceleration), and displays live subtitles in a transparent, floating overlay that **never steals keyboard focus** while you type, take notes, or interpret.

---

## 🌟 Key Features

* 🔒 **100% Offline & Private**: Audio never leaves your computer. No cloud APIs, no subscriptions, fully HIPAA & confidential meeting friendly.
* 🌐 **Dual-Pane Bilingual Mode (Made for Interpreters)**:
  * **Left Column (🇺🇸 English / Doctor)**: High-contrast Cyan text (`#00E5FF`).
  * **Right Column (🇪🇸 Spanish / Patient)**: High-contrast Neon Yellow text (`#FFE600`).
  * Automatically detects the spoken language and routes it to the proper column!
* 📺 **Single-Column Mode (For General Content)**:
  * Seamless transcription for YouTube videos, webinars, Zoom/Teams lectures, podcasts, or movies.
* ⌨️ **No-Focus Stealing**: The floating window lets you click through, drag, and read while remaining active in Word, your CRM, EHR, or notepad without losing your cursor!
* 📋 **Smart Clipboard Copy**: One-click copying of English-only, Spanish-only, or the entire dialogue formatted cleanly.

---

## 🖥️ System Requirements

* **Operating System**: Windows 10 or Windows 11 (64-bit).
* **Hardware**:
  * **Recommended**: NVIDIA GeForce GPU (RTX 3060, RTX 2060, or newer with 6GB+ VRAM) for ultra-fast, near-zero latency transcription.
  * **Minimum (CPU mode)**: Any modern Intel Core i5/i7 or AMD Ryzen processor. (Tip: Use the `small` or `base` model in Settings for smooth CPU playback).

---

## 🛠️ Step-by-Step "Foolproof" Setup (5 Minutes)

### Step 1: Install Python

If you already have Python installed (version 3.10 or 3.11), you can skip to Step 2.

1. Go to the official Python download page:
   👉 **[Download Python 3.11 for Windows](https://www.python.org/downloads/release/python-3119/)** (scroll to the bottom and download the **Windows installer (64-bit)**).
2. Run the installer file.
3. ⚠️ **CRITICAL STEP (DO NOT MISS THIS!)**:
   * On the very first screen of the installer, look at the bottom.
   * **CHECK the box that says:**
     ```
     [X] Add python.exe to PATH
     ```
   * *(If you do not check this box, Windows will not recognize Python commands).*
4. Click **Install Now** and wait for it to complete.

---

### Step 2: Install Dependencies with the 1-Click Installer

We created an automatic installer script so you don't have to fiddle with command prompts or manual typing:

1. In this project folder, find the file:
   👉 **`install.bat`**
2. **Double-click `install.bat`**.
3. A window will open. It will ask:
   ```text
   Select your hardware setup:
     [1] NVIDIA Graphics Card (RTX / GTX)  - RECOMMENDED (Ultra-fast GPU)
     [2] Standard CPU / Intel / AMD        - (CPU Fallback Mode)
   ```
4. Type **`1`** (if you have an NVIDIA GPU) or **`2`** (if you don't), and press **Enter**.
5. Wait for the installer to finish downloading the libraries. When it says **`[SUCCESS]`**, press any key to close the window.

> **Note for Advanced Users (Manual CLI Install)**:
> If you prefer using PowerShell/CMD manually:
> ```bash
> # For NVIDIA GPU:
> pip install torch torchaudio --index-url https://download.pytorch.org/whl/cu121
> pip install -r requirements.txt
>
> # Or for CPU-only:
> pip install torch torchaudio
> pip install -r requirements.txt
> ```

---

## 🚀 How to Run the Application

You have two launchers available in the folder:

### 1. Normal Mode (Recommended — Clean Floating Window)
Double-click **`start_captions.bat`**.
* The floating subtitle bar will appear over your screen with no black terminal window behind it.

### 2. Debug Mode (With Console & Live Telemetry)
Double-click **`start_debug.bat`**.
* Launches the program alongside a console window showing audio levels, detected language, and latency logs. Ideal if you want to troubleshoot audio devices.

> ⏳ **First Run Notice**: The first time you press `[▶ Start]`, the AI model (`large-v3-turbo`, ~1.6 GB) will download once automatically. Depending on your internet speed, this might take 1–3 minutes. Subsequent launches will start instantly!

---

## 🎧 Setting Up Audio for Zoom, Teams, Google Meet & Web

This program captures **Loopback Audio** (whatever sound is playing out of your Windows default speakers or headphones).

1. Put on your headphones and join your call (Zoom, Teams, Meet, or open a YouTube video).
2. In Zoom / Teams, make sure your **Speaker output** is set to the same device you hear in Windows (e.g. *Logitech USB Headset*, *Realtek High Definition Audio*, etc.).
3. In the Live Captions floating window, click **`▶ Start`**.
4. As soon as the other person speaks, captions will begin flowing across the screen!

---

## 🎛️ Floating Controls Guide

| Button | Action |
| :--- | :--- |
| **`▶ Start` / `⏹ Stop`** | Starts or pauses live listening and transcription. |
| **`⚙️ Settings`** | Opens preferences: switch between Dual-Pane and Single-Column, select audio devices, change fonts, colors, or prompt. |
| **`A+` / `A-`** | Increase or decrease text font size in real time. |
| **`📋 Copy`** | Copies the transcript to your clipboard (allows copying Left Pane, Right Pane, or Both). |
| **`🗑️ Clear`** | Clears the current transcript history from the screen. |
| **`✕`** | Closes the app and unloads the model safely from GPU memory. |
| **Resize & Move** | Click and drag the top title bar to move the window; grab the bottom-right corner to resize. |

---

## ⚙️ Customization & Settings Panel

Click **`⚙️ Settings`** to customize:

* **View Mode**:
  * **Dual-Pane (Split View)**: Automatically routes English dialogue to the left and Spanish to the right.
  * **Single-Column (Universal)**: One continuous stream for webinars, videos, and multi-language meetings.
* **Audio Device**: If you use multiple sound cards, switch explicitly to your headset or virtual audio cable.
* **Whisper Model**:
  * `large-v3-turbo` *(Default)*: Best accuracy for medical/legal terminology (requires NVIDIA GPU).
  * `medium` / `small` / `base`: Lighter models if you are running on a laptop CPU without dedicated graphics.
* **Colors & Opacity**: Adjust background darkness/transparency and text colors to match your dark/light workspace.

---

## ❓ Frequently Asked Questions & Troubleshooting

### Q1: "Windows says 'python is not recognized as an internal or external command'"
* **Fix**: You didn't check the `Add python.exe to PATH` option during Python installation. Re-run the Python installer, choose **Modify**, and check the PATH option.

### Q2: "I clicked Start, but nothing is transcribing"
1. Verify that audio is actually playing through your computer.
2. Open **`⚙️ Settings`** and check the **Audio Device** dropdown. Select your primary headphones/speakers and click **Save**.
3. If the other person is speaking very quietly, increase their volume in Zoom/Teams so the Voice Activity Detector (VAD) registers speech clearly.

### Q3: "It's lagging or using too much CPU"
* If you don't have an NVIDIA GPU, open **`⚙️ Settings`**, change the model from `large-v3-turbo` to `small` or `base`, and set Device to `cpu`.

### Q4: "Can I use this for languages other than English and Spanish?"
* **Yes!** Faster-whisper supports 99+ languages. In Single-Column mode, it will transcribe any language being spoken. In Settings, you can set the language to automatic or force a specific one.

---

## 📄 License & Credits
Built with [faster-whisper](https://github.com/SYSTRAN/faster-whisper), [Silero VAD](https://github.com/snakers4/silero-vad), [SoundCard](https://github.com/bastibe/SoundCard), and [PyQt6](https://www.riverbankcomputing.com/software/pyqt/).
Designed for simultaneous and consecutive medical/conference interpreters.
