# 🎤 Live Mic Transcriber (CPU Only)

A lightweight desktop GUI that captures microphone audio and transcribes it live (or in batch) using OpenAI Whisper running on CPU. Built with `tkinter`, `pyaudio`, and `openai-whisper`.


---

## Features

- Live microphone capture and continuous transcription in short segments
- Batch transcription mode to transcribe entire captured audio after stopping
- Simple Tkinter GUI with audio level indicator, segment counters, and start/stop controls
- CPU-only friendly (no GPU required) — suitable for laptops and machines without CUDA

---

## Files

- `gui-whisper.py` — main application

---

## Prerequisites (system)

The app requires several system packages, notably `ffmpeg` (used internally by Whisper for audio), and PortAudio development/runtime for `PyAudio`.

### Arch Linux / Manjaro

```bash
sudo pacman -Syu ffmpeg portaudio python-pip python-virtualenv
# Install PyAudio from Pacman (prebuilt):
sudo pacman -S python-pyaudio
```

### Debian / Ubuntu

```bash
sudo apt update
sudo apt install -y ffmpeg portaudio19-dev python3-venv python3-dev build-essential
```

*(After system deps are installed, create a Python virtual environment and install Python packages — see below.)*

---

## Python requirements

Create a virtual environment and install required Python packages. This repository ships a `requirements.txt` (example shown below).



---

## Quick install (recommended)

Open a terminal in the project folder and run:

```bash
# 1) Create a Python venv
python3 -m venv .venv
source .venv/bin/activate

# 2) Upgrade pip
pip install --upgrade pip setuptools wheel

# 3) Install CPU PyTorch (important). Follow PyTorch's instructions — example command for many Linux CPUs:
# pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cpu

# 4) Install the rest
pip install -r requirements.txt
```

> If `pip install pyaudio` fails, prefer installing a system package (e.g., `python-pyaudio` on Arch) or install PortAudio developer headers then `pip install pyaudio`.

---

## Run the app

With the virtualenv activated and dependencies installed:

```bash
python gui-whisper.py
```

The GUI will open and Whisper will be loaded in CPU-only mode. When the model finishes loading the `Start Live Transcription` button will become enabled.




---


## Troubleshooting

- **PyAudio installation errors:**
  - On Arch, install `python-pyaudio` via pacman to avoid building from source.
  - On Debian/Ubuntu install `portaudio19-dev` and `python3-dev` before `pip install pyaudio`.

- **Whisper model fails to load / out-of-memory:**
  - Choose a smaller model (`tiny`, `base`) in the GUI.
  - CPU-only inference is slower; allow time for model load.

- **Missing `ffmpeg` errors:** install `ffmpeg` with your package manager (e.g., `sudo pacman -S ffmpeg` on Arch or `sudo apt install ffmpeg` on Debian/Ubuntu).

---



