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
