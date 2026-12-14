# Air Drawing Studio (Hardened)

A modular, offline-first real-time air drawing application built with **Python**, **OpenCV**, **MediaPipe Tasks API**, and **NumPy**.

## Features

- **Real-time Hand Tracking & Gesture Engine**:
  - **Index finger up**: Draw / use active tool (`PEN`, `LINE`, `RECT`, `CIRC`, `ERASE`)
  - **Peace sign**: Cycle drawing colors (with cooldown)
  - **Closed fist**: Localized eraser (never wipes your whole canvas accidentally)
  - **Open palm**: Pause drawing
  - Frame debouncing (`STABLE_FRAMES`) and EMA pointer smoothing (`SMOOTHING_ALPHA`)
- **Canvas & Shape Tools**:
  - Freehand pen, straight line, rectangle, circle, and localized eraser
  - Multi-step **Undo / Redo** stack (`Z` / `Y` or toolbar hover)
  - Adjustable brush size (`+` / `-`)
- **Hands-Free Hoverable Toolbar**:
  - Hover your finger over top-bar buttons to switch colors, tools, undo/redo, or hold-to-clear (`1.5s` safety dwell)
- **Privacy, Security & Telemetry**:
  - **Canvas-only transparent PNG export by default** (`S`), with optional composite toggle (`E`)
  - **Camera Privacy Mute** (`M`)
  - **SHA-256 model integrity check** on `models/hand_landmarker.task`
  - **Timestamped exports** in `exports/` with disk-space and max-recording-duration guards (`R`)
  - **Live Debug HUD** (`D`) and frame-free JSON/CSV telemetry export (`B`)

## Setup & Run

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python security.py --download
python main.py
```

## Run Tests & Offline Benchmark

```powershell
python -m unittest discover -s tests -v
python benchmark.py --frames 30
```
