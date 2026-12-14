const drawCanvas = document.getElementById("drawCanvas");
const previewCanvas = document.getElementById("previewCanvas");
const ctx = drawCanvas.getContext("2d");
const pctx = previewCanvas.getContext("2d");
const webcamEl = document.getElementById("webcam");
const cameraGateEl = document.getElementById("cameraGate");

const HAND_CONNECTIONS = [
  [0, 1], [1, 2], [2, 3], [3, 4],
  [0, 5], [5, 6], [6, 7], [7, 8],
  [5, 9], [9, 10], [10, 11], [11, 12],
  [9, 13], [13, 14], [14, 15], [15, 16],
  [13, 17], [17, 18], [18, 19], [19, 20],
  [0, 17],
];

const SWATCHES = [...document.querySelectorAll(".swatch")];
let activeColorIdx = 0;
let activeColor = SWATCHES[0].dataset.color;
let activeTool = "PEN";
let brushSize = 6;
let isDrawing = false;
let startPt = null;
let lastPt = null;
let undoStack = [];
let redoStack = [];
let camStream = null;

// Browser MediaPipe hand-tracking state
let handLandmarker = null;
let lastVideoTime = -1;
let candidateGesture = null;
let candidateCount = 0;
let stableGesture = "NO HAND";
let lastTriggeredGesture = null;
let lastColorChangeTs = 0;
let smoothedHandPt = null;
let handStrokeActive = false;
let handPrevPt = null;
let handShapeStart = null;
let handShapeEnd = null;

const STABLE_FRAMES = 2;
const SMOOTHING_ALPHA = 0.55;
const COLOR_COOLDOWN_MS = 800;

const toastEl = document.getElementById("toast");
let toastTimer = null;
function showToast(msg) {
  toastEl.textContent = msg;
  toastEl.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => toastEl.classList.remove("show"), 2400);
}

function pushUndo() {
  if (undoStack.length >= 25) undoStack.shift();
  undoStack.push(ctx.getImageData(0, 0, drawCanvas.width, drawCanvas.height));
  redoStack = [];
  document.getElementById("undoVal").textContent = undoStack.length;
}

function selectColorByIndex(idx) {
  activeColorIdx = ((idx % SWATCHES.length) + SWATCHES.length) % SWATCHES.length;
  SWATCHES.forEach((b) => b.classList.remove("active"));
  SWATCHES[activeColorIdx].classList.add("active");
  activeColor = SWATCHES[activeColorIdx].dataset.color;
}

function getCanvasPoint(e) {
  const rect = drawCanvas.getBoundingClientRect();
  return {
    x: (e.clientX - rect.left) * (drawCanvas.width / rect.width),
    y: (e.clientY - rect.top) * (drawCanvas.height / rect.height),
  };
}

function drawShape(targetCtx, tool, p1, p2, color, size) {
  targetCtx.save();
  targetCtx.strokeStyle = color;
  targetCtx.lineWidth = size;
  targetCtx.lineCap = "round";
  targetCtx.beginPath();
  if (tool === "LINE") {
    targetCtx.moveTo(p1.x, p1.y);
    targetCtx.lineTo(p2.x, p2.y);
  } else if (tool === "RECT") {
    targetCtx.strokeRect(p1.x, p1.y, p2.x - p1.x, p2.y - p1.y);
    targetCtx.restore();
    return;
  } else if (tool === "CIRC") {
    const r = Math.hypot(p2.x - p1.x, p2.y - p1.y);
    targetCtx.arc(p1.x, p1.y, r, 0, Math.PI * 2);
  }
  targetCtx.stroke();
  targetCtx.restore();
}

function drawSegment(p1, p2, color, size, isEraser) {
  ctx.save();
  ctx.globalCompositeOperation = isEraser ? "destination-out" : "source-over";
  ctx.strokeStyle = color;
  ctx.fillStyle = color;
  ctx.lineWidth = isEraser ? size * 2.5 : size;
  ctx.lineCap = "round";
  if (p1) {
    ctx.beginPath();
    ctx.moveTo(p1.x, p1.y);
    ctx.lineTo(p2.x, p2.y);
    ctx.stroke();
  } else {
    ctx.beginPath();
    ctx.arc(p2.x, p2.y, ctx.lineWidth / 2, 0, Math.PI * 2);
    ctx.fill();
  }
  ctx.restore();
}

// Mouse / touch drawing
drawCanvas.addEventListener("pointerdown", (e) => {
  isDrawing = true;
  const pt = getCanvasPoint(e);
  startPt = pt;
  lastPt = pt;
  pushUndo();
  if (activeTool === "PEN" || activeTool === "ERASE") {
    drawSegment(null, pt, activeColor, brushSize, activeTool === "ERASE");
  }
});

drawCanvas.addEventListener("pointermove", (e) => {
  if (!isDrawing) return;
  const pt = getCanvasPoint(e);
  if (activeTool === "PEN" || activeTool === "ERASE") {
    drawSegment(lastPt, pt, activeColor, brushSize, activeTool === "ERASE");
    lastPt = pt;
  } else {
    pctx.clearRect(0, 0, previewCanvas.width, previewCanvas.height);
    drawShape(pctx, activeTool, startPt, pt, activeColor, brushSize);
  }
});

function finishPointerStroke(e) {
  if (!isDrawing) return;
  isDrawing = false;
  if (activeTool !== "PEN" && activeTool !== "ERASE" && startPt) {
    const pt = getCanvasPoint(e);
    pctx.clearRect(0, 0, previewCanvas.width, previewCanvas.height);
    drawShape(ctx, activeTool, startPt, pt, activeColor, brushSize);
  }
  startPt = null;
  lastPt = null;
}
drawCanvas.addEventListener("pointerup", finishPointerStroke);
drawCanvas.addEventListener("pointerleave", finishPointerStroke);

// Toolbar controls
SWATCHES.forEach((btn, idx) => {
  btn.addEventListener("click", () => {
    selectColorByIndex(idx);
    showToast("Color selected");
  });
});

document.querySelectorAll("[data-tool]").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll("[data-tool]").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    activeTool = btn.dataset.tool;
    document.getElementById("toolVal").textContent = activeTool;
  });
});

document.getElementById("brushSize").addEventListener("input", (e) => {
  brushSize = Number(e.target.value);
  document.getElementById("brushSizeVal").textContent = `${brushSize}px`;
});

document.getElementById("undoBtn").addEventListener("click", () => {
  if (!undoStack.length) return;
  redoStack.push(ctx.getImageData(0, 0, drawCanvas.width, drawCanvas.height));
  ctx.putImageData(undoStack.pop(), 0, 0);
  document.getElementById("undoVal").textContent = undoStack.length;
  showToast("Undo");
});

document.getElementById("redoBtn").addEventListener("click", () => {
  if (!redoStack.length) return;
  undoStack.push(ctx.getImageData(0, 0, drawCanvas.width, drawCanvas.height));
  ctx.putImageData(redoStack.pop(), 0, 0);
  document.getElementById("undoVal").textContent = undoStack.length;
  showToast("Redo");
});

document.getElementById("clearBtn").addEventListener("click", () => {
  pushUndo();
  ctx.clearRect(0, 0, drawCanvas.width, drawCanvas.height);
  showToast("Canvas cleared");
});

document.getElementById("saveBtn").addEventListener("click", async () => {
  const dataUrl = drawCanvas.toDataURL("image/png");
  try {
    const res = await fetch("/api/save-png", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ image: dataUrl }),
    });
    const data = await res.json();
    if (res.ok) showToast(`Saved ${data.filename}`);
    else showToast(`Save error: ${data.error}`);
  } catch {
    showToast("Save failed");
  }
});

// Hand gesture classification & tracking
function classifyLandmarks(lms) {
  const indexUp = lms[8].y < lms[6].y;
  const middleUp = lms[12].y < lms[10].y;
  const ringUp = lms[16].y < lms[14].y;
  const pinkyUp = lms[20].y < lms[18].y;
  const thumbDist = Math.hypot(lms[4].x - lms[5].x, lms[4].y - lms[5].y);
  const palmWidth = Math.hypot(lms[5].x - lms[17].x, lms[5].y - lms[17].y);
  const thumbUp = palmWidth > 0 && thumbDist > 0.4 * palmWidth;

  if (indexUp && middleUp && ringUp && pinkyUp && thumbUp) return "PAUSE DRAWING";
  if (indexUp && middleUp && !ringUp && !pinkyUp) return "CHANGE COLOR";
  if (!indexUp && !middleUp && !ringUp && !pinkyUp) return "ERASE";
  if (indexUp && !middleUp) return "DRAW";
  return "NO GESTURE";
}

function finalizeHandStroke() {
  if (handShapeStart && handShapeEnd) {
    drawShape(ctx, activeTool, handShapeStart, handShapeEnd, activeColor, brushSize);
  }
  handStrokeActive = false;
  handPrevPt = null;
  handShapeStart = null;
  handShapeEnd = null;
}

async function initHandLandmarker() {
  if (handLandmarker) return handLandmarker;
  showToast("Loading fast GPU hand tracking...");
  const vision = await import("https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/vision_bundle.mjs");
  const fileset = await vision.FilesetResolver.forVisionTasks(
    "https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/wasm"
  );
  const baseOpts = {
    runningMode: "VIDEO",
    numHands: 1,
    minHandDetectionConfidence: 0.5,
    minHandPresenceConfidence: 0.5,
    minTrackingConfidence: 0.5,
  };
  try {
    handLandmarker = await vision.HandLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: "/models/hand_landmarker.task", delegate: "GPU" },
      ...baseOpts,
    });
  } catch {
    handLandmarker = await vision.HandLandmarker.createFromOptions(fileset, {
      baseOptions: { modelAssetPath: "/models/hand_landmarker.task", delegate: "CPU" },
      ...baseOpts,
    });
  }
  return handLandmarker;
}

function stopCamera() {
  if (camStream) {
    camStream.getTracks().forEach((t) => t.stop());
    camStream = null;
  }
  finalizeHandStroke();
  smoothedHandPt = null;
  pctx.clearRect(0, 0, previewCanvas.width, previewCanvas.height);
  webcamEl.style.display = "none";
  document.getElementById("camBtn").textContent = "Start Webcam";
  document.getElementById("camVal").textContent = "MUTED";
  document.getElementById("gestureVal").textContent = "WAITING";
}

async function startCameraAndTracking() {
  if (camStream) {
    stopCamera();
    showToast("Camera muted");
    return;
  }
  try {
    camStream = await navigator.mediaDevices.getUserMedia({
      video: { width: { ideal: 960 }, height: { ideal: 560 }, frameRate: { ideal: 60, min: 30 }, facingMode: "user" },
    });
    webcamEl.srcObject = camStream;
    await webcamEl.play();
    webcamEl.style.display = "block";
    cameraGateEl.classList.add("hidden");
    document.getElementById("camBtn").textContent = "Mute Webcam";
    document.getElementById("camVal").textContent = "LIVE";

    try {
      await initHandLandmarker();
      showToast("Camera & Air Hand Tracking ready!");
    } catch (err) {
      console.error(err);
      showToast("Webcam active (hand model failed to load; mouse still works)");
    }
  } catch {
    document.getElementById("camVal").textContent = "DENIED";
    showToast("Camera permission denied. Allow camera access or use Mouse/Touch.");
  }
}

document.getElementById("camBtn").addEventListener("click", startCameraAndTracking);
document.getElementById("grantCamBtn").addEventListener("click", startCameraAndTracking);
document.getElementById("mouseOnlyBtn").addEventListener("click", () => {
  cameraGateEl.classList.add("hidden");
  showToast("Mouse / Touch mode active");
});

function processHandFrame(now) {
  if (!camStream || !handLandmarker || webcamEl.readyState < 2) return;
  if (webcamEl.currentTime === lastVideoTime) return;
  lastVideoTime = webcamEl.currentTime;

  const result = handLandmarker.detectForVideo(webcamEl, now);
  pctx.clearRect(0, 0, previewCanvas.width, previewCanvas.height);

  let rawGesture = "NO HAND";
  let rawPt = null;

  if (result.landmarks && result.landmarks.length > 0) {
    const lms = result.landmarks[0];
    rawGesture = classifyLandmarks(lms);

    // Mirror X to match flipped video
    const toCanvas = (lm) => ({
      x: (1 - lm.x) * drawCanvas.width,
      y: lm.y * drawCanvas.height,
    });
    rawPt = toCanvas(lms[8]);

    // Draw blue skeleton lines and bright green landmark dots (matching demo photo)
    pctx.save();
    pctx.strokeStyle = "#0066ff";
    pctx.lineWidth = 2.5;
    for (const [a, b] of HAND_CONNECTIONS) {
      const pa = toCanvas(lms[a]);
      const pb = toCanvas(lms[b]);
      pctx.beginPath();
      pctx.moveTo(pa.x, pa.y);
      pctx.lineTo(pb.x, pb.y);
      pctx.stroke();
    }
    pctx.fillStyle = "#00ff00";
    for (const lm of lms) {
      const pt = toCanvas(lm);
      pctx.beginPath();
      pctx.arc(pt.x, pt.y, 5, 0, Math.PI * 2);
      pctx.fill();
    }
    pctx.restore();
  }

  if (rawGesture === candidateGesture) {
    candidateCount++;
  } else {
    candidateGesture = rawGesture;
    candidateCount = 1;
  }
  if (candidateCount >= STABLE_FRAMES) {
    stableGesture = candidateGesture;
  }
  const confirmed = rawGesture === stableGesture && candidateCount >= STABLE_FRAMES;
  const displayGesture = confirmed ? stableGesture : "CHECKING...";
  document.getElementById("gestureVal").textContent = displayGesture;

  // On-canvas HUD matching demo photo
  pctx.save();
  pctx.font = "bold 20px system-ui, sans-serif";
  pctx.fillStyle = rawPt ? "#00ff00" : "#ff3b3b";
  pctx.fillText(rawPt ? "HAND DETECTED" : "NO HAND", 20, 36);
  pctx.fillStyle = confirmed ? "#00ff00" : "#facc15";
  pctx.fillText(displayGesture, 20, 68);
  const colorName = (SWATCHES[activeColorIdx].title || "COLOR").toUpperCase();
  pctx.fillStyle = activeColor;
  pctx.fillText(`CURRENT COLOR: ${colorName}`, 20, 100);
  pctx.restore();

  if (confirmed && stableGesture === "CHANGE COLOR" && lastTriggeredGesture !== "CHANGE COLOR") {
    if (now - lastColorChangeTs >= COLOR_COOLDOWN_MS) {
      selectColorByIndex(activeColorIdx + 1);
      lastColorChangeTs = now;
      showToast("Color switched via Peace gesture");
    }
  }
  if (confirmed) lastTriggeredGesture = stableGesture;

  if (confirmed && (stableGesture === "DRAW" || stableGesture === "ERASE") && rawPt) {
    smoothedHandPt = smoothedHandPt
      ? {
          x: SMOOTHING_ALPHA * rawPt.x + (1 - SMOOTHING_ALPHA) * smoothedHandPt.x,
          y: SMOOTHING_ALPHA * rawPt.y + (1 - SMOOTHING_ALPHA) * smoothedHandPt.y,
        }
      : rawPt;

    const isErasing = stableGesture === "ERASE" || activeTool === "ERASE";
    if (isErasing || activeTool === "FREEHAND" || activeTool === "PEN") {
      if (!handStrokeActive) {
        pushUndo();
        handStrokeActive = true;
      }
      drawSegment(handPrevPt, smoothedHandPt, activeColor, brushSize, isErasing);
      handPrevPt = smoothedHandPt;
    } else {
      if (!handStrokeActive) {
        pushUndo();
        handStrokeActive = true;
      }
      if (!handShapeStart) handShapeStart = smoothedHandPt;
      handShapeEnd = smoothedHandPt;
      drawShape(pctx, activeTool, handShapeStart, handShapeEnd, activeColor, brushSize);
    }

    pctx.save();
    pctx.strokeStyle = isErasing ? "#ef4444" : activeColor;
    pctx.lineWidth = 2;
    pctx.beginPath();
    pctx.arc(smoothedHandPt.x, smoothedHandPt.y, isErasing ? brushSize * 1.5 : brushSize + 3, 0, Math.PI * 2);
    pctx.stroke();
    pctx.restore();
  } else {
    finalizeHandStroke();
    smoothedHandPt = null;
  }
}

async function loadStatus() {
  try {
    const res = await fetch("/api/status");
    const data = await res.json();
    document.getElementById("modelHashVal").textContent = data.model_verified ? "OK" : "MISSING";
    document.getElementById("benchBox").textContent = data.latest_benchmark
      ? JSON.stringify(data.latest_benchmark, null, 2)
      : "No benchmark run yet. Run: python benchmark.py";
  } catch {
    document.getElementById("benchBox").textContent = "Could not load server status.";
  }
}
document.getElementById("refreshBenchBtn").addEventListener("click", loadStatus);
loadStatus();

// Main animation + FPS loop
let frames = 0;
let lastFpsTs = performance.now();
function loop(now) {
  processHandFrame(now);
  frames++;
  if (now - lastFpsTs >= 1000) {
    document.getElementById("fpsVal").textContent = ((frames * 1000) / (now - lastFpsTs)).toFixed(1);
    frames = 0;
    lastFpsTs = now;
  }
  requestAnimationFrame(loop);
}
requestAnimationFrame(loop);
