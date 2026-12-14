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
