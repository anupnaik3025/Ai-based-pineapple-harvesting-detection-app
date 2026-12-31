/**
 * Pineapple Harvest Checker — Simple, everyday UI controller.
 */
(() => {
  const STAGE_COLORS = {
    ready: "#22c55e",
    almost: "#facc15",
    unripe: "#2dd4bf",
    overripe: "#fb923c",
    none: "#94a3b8"
  };

  const PLAIN_ACTION_PILLS = {
    READY: "PICK TODAY",
    WAIT_3_TO_7_DAYS: "WAIT 3-7 DAYS",
    DO_NOT_HARVEST: "WAIT 10-21 DAYS",
    HARVEST_IMMEDIATELY_PROCESS: "PICK NOW FOR JUICE",
    NO_FRUIT: "NOT A PINEAPPLE"
  };

  const SCALE_PERCENT = {
    UNRIPE: "12.5%",
    ALMOST_READY: "37.5%",
    READY_TO_HARVEST: "62.5%",
    OVERRIPE: "87.5%"
  };

  const SAMPLE_SHORT_NAMES = {
    "ready_golden_pineapple.jpg": "Ripe Pineapple",
    "unripe_green_pineapple.jpg": "Unripe Pineapple",
    "almost_ready_pineapple.jpg": "Almost Ready",
    "overripe_pineapple.jpg": "Overripe",
    "non_pineapple_banana.jpg": "Banana (Test Guard)"
  };

  const state = {
    mode: "upload",
    stream: null,
    autoScanTimer: null,
    isAnalyzing: false,
    lastResult: null,
    selectedDetectionIdx: 0
  };

  const el = {
    engineStatus: document.getElementById("engineStatus"),
    engineStatusText: document.getElementById("engineStatusText"),
    btnToggleHistory: document.getElementById("btnToggleHistory"),
    btnCloseHistory: document.getElementById("btnCloseHistory"),
    historyDrawer: document.getElementById("historyDrawer"),
    btnModeUpload: document.getElementById("btnModeUpload"),
    btnModeCamera: document.getElementById("btnModeCamera"),
    uploadControls: document.getElementById("uploadControls"),
    cameraControls: document.getElementById("cameraControls"),
    dropzone: document.getElementById("dropzone"),
    fileInput: document.getElementById("fileInput"),
    cameraSelect: document.getElementById("cameraSelect"),
    btnStopCamera: document.getElementById("btnStopCamera"),
    btnCaptureSave: document.getElementById("btnCaptureSave"),
    chkAutoScan: document.getElementById("chkAutoScan"),
    cameraError: document.getElementById("cameraError"),
    stageFrame: document.getElementById("stageFrame"),
    cameraVideo: document.getElementById("cameraVideo"),
    previewImage: document.getElementById("previewImage"),
    overlayCanvas: document.getElementById("overlayCanvas"),
    emptyStage: document.getElementById("emptyStage"),
    scanSpinner: document.getElementById("scanSpinner"),
    samplesList: document.getElementById("samplesList"),
    verdictCard: document.getElementById("verdictCard"),
    latencyBadge: document.getElementById("latencyBadge"),
    decisionPill: document.getElementById("decisionPill"),
    statConf: document.getElementById("statConf"),
    verdictTitle: document.getElementById("verdictTitle"),
    verdictSummary: document.getElementById("verdictSummary"),
    detectionTabsWrap: document.getElementById("detectionTabsWrap"),
    detectionTabs: document.getElementById("detectionTabs"),
    statCount: document.getElementById("statCount"),
    fruitDetails: document.getElementById("fruitDetails"),
    meterLabel: document.getElementById("meterLabel"),
    scaleMarker: document.getElementById("scaleMarker"),
    textHarvestWindow: document.getElementById("textHarvestWindow"),
    textExplanation: document.getElementById("textExplanation"),
    textStorage: document.getElementById("textStorage"),
    metricYellowing: document.getElementById("metricYellowing"),
    metricGreen: document.getElementById("metricGreen"),
    metricCrown: document.getElementById("metricCrown"),
    statReady: document.getElementById("statReady"),
    scanActions: document.getElementById("scanActions"),
    btnDownloadPdf: document.getElementById("btnDownloadPdf"),
    feedbackToast: document.getElementById("feedbackToast"),
    historyTableBody: document.getElementById("historyTableBody"),
    kpiTotalScans: document.getElementById("kpiTotalScans"),
    kpiReady: document.getElementById("kpiReady")
  };

  function setInputMode(mode) {
    state.mode = mode;
    el.btnModeUpload.classList.toggle("active", mode === "upload");
    el.btnModeCamera.classList.toggle("active", mode === "camera");
    el.uploadControls.classList.toggle("hidden", mode !== "upload");
    el.cameraControls.classList.toggle("hidden", mode !== "camera");

    if (mode === "upload") {
      stopCamera();
    } else {
      startCamera();
    }
  }

  function clearOverlay() {
    const ctx = el.overlayCanvas.getContext("2d");
    el.overlayCanvas.width = el.stageFrame.clientWidth;
    el.overlayCanvas.height = el.stageFrame.clientHeight;
    ctx.clearRect(0, 0, el.overlayCanvas.width, el.overlayCanvas.height);
  }

  function getMediaContentRect() {
    const boxW = el.stageFrame.clientWidth;
    const boxH = el.stageFrame.clientHeight;
    let srcW = 0;
    let srcH = 0;
    if (!el.cameraVideo.classList.contains("hidden") && el.cameraVideo.videoWidth > 0) {
      srcW = el.cameraVideo.videoWidth;
      srcH = el.cameraVideo.videoHeight;
    } else if (!el.previewImage.classList.contains("hidden") && el.previewImage.naturalWidth > 0) {
      srcW = el.previewImage.naturalWidth;
      srcH = el.previewImage.naturalHeight;
    }
    if (!srcW || !srcH) return { x: 0, y: 0, width: boxW, height: boxH };
    const scale = Math.min(boxW / srcW, boxH / srcH);
    const width = srcW * scale;
    const height = srcH * scale;
    return { x: (boxW - width) / 2, y: (boxH - height) / 2, width, height };
  }

  function drawBoundingBoxes(result) {
    const canvas = el.overlayCanvas;
    canvas.width = el.stageFrame.clientWidth;
    canvas.height = el.stageFrame.clientHeight;
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (!result || !result.detections || !result.detections.length) return;

    const rect = getMediaContentRect();
    result.detections.forEach((det, idx) => {
      const color = STAGE_COLORS[det.badge_tone] || "#22c55e";
      const isSelected = idx === state.selectedDetectionIdx;
      const bx = rect.x + det.bbox.x1 * rect.width;
      const by = rect.y + det.bbox.y1 * rect.height;
      const bw = (det.bbox.x2 - det.bbox.x1) * rect.width;
      const bh = (det.bbox.y2 - det.bbox.y1) * rect.height;

      ctx.save();
      ctx.strokeStyle = color;
      ctx.lineWidth = isSelected ? 3.5 : 2;
      if (!isSelected) ctx.globalAlpha = 0.7;
      ctx.strokeRect(bx, by, bw, bh);

      const label = `${det.stage_label} (${Math.round(det.ripeness_confidence * 100)}%)`;
      ctx.font = "bold 12px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
      const tagW = ctx.measureText(label).width + 14;
      const tagH = 22;
      const tagX = Math.max(4, Math.min(bx, canvas.width - tagW - 4));
      const tagY = by > 28 ? by - tagH - 4 : by + 6;

      ctx.fillStyle = "rgba(4, 13, 10, 0.88)";
      ctx.fillRect(tagX, tagY, tagW, tagH);
      ctx.strokeStyle = color;
      ctx.lineWidth = 1.5;
      ctx.strokeRect(tagX, tagY, tagW, tagH);
      ctx.fillStyle = color;
      ctx.fillText(label, tagX + 7, tagY + 15);
      ctx.restore();
    });
  }

  function renderSelectedDetection(idx) {
    const res = state.lastResult;
    if (!res || !res.detections || !res.detections[idx]) {
      el.fruitDetails.classList.add("hidden");
      return;
    }
    state.selectedDetectionIdx = idx;
    const det = res.detections[idx];
    el.fruitDetails.classList.remove("hidden");

    el.detectionTabs.querySelectorAll(".det-tab").forEach((btn, i) => {
      btn.classList.toggle("active", i === idx);
    });

    el.meterLabel.textContent = det.stage_label;
    el.scaleMarker.style.left = SCALE_PERCENT[det.stage_code] || "50%";
    el.textHarvestWindow.textContent = det.harvest_window;
    el.textExplanation.textContent = det.explanation;
    el.textStorage.textContent = det.storage_guidance;

    const bot = det.botanical;
    el.metricYellowing.textContent = `${bot.yellowing_pct.toFixed(0)}%`;
    el.metricGreen.textContent = `${bot.green_shell_pct.toFixed(0)}%`;
    el.metricCrown.textContent = `${bot.crown_freshness_pct.toFixed(0)}%`;
    el.statReady.textContent = String(res.ready_count);

    if (res.scan_id) {
      el.scanActions.classList.remove("hidden");
      el.btnDownloadPdf.href = Api.getReportUrl(res.scan_id);
      el.feedbackToast.textContent = "";
    } else {
      el.scanActions.classList.add("hidden");
    }

    drawBoundingBoxes(res);
  }

  function renderResult(result) {
    state.lastResult = result;
    state.selectedDetectionIdx = 0;

    el.verdictCard.dataset.tone = result.overall_badge_tone || "none";
    el.latencyBadge.textContent = `Checked in ${Math.round(result.inference_ms)} ms`;
    el.decisionPill.textContent =
      PLAIN_ACTION_PILLS[result.overall_harvest_decision] || "RESULT";
    el.statConf.textContent = `${Math.round(result.overall_confidence * 100)}% sure`;
    el.verdictTitle.textContent = result.overall_stage_label;
    el.verdictSummary.textContent = result.summary;
    el.statCount.textContent = String(result.pineapple_count);

    if (result.detections && result.detections.length > 1) {
      el.detectionTabsWrap.classList.remove("hidden");
      el.detectionTabs.innerHTML = result.detections
        .map(
          (d, i) =>
            `<button class="det-tab ${i === 0 ? "active" : ""}" data-idx="${i}">
              Pineapple #${d.detection_id} (${d.stage_label})
            </button>`
        )
        .join("");
      el.detectionTabs.querySelectorAll(".det-tab").forEach((btn) => {
        btn.addEventListener("click", () => renderSelectedDetection(Number(btn.dataset.idx)));
      });
    } else {
      el.detectionTabsWrap.classList.add("hidden");
      el.detectionTabs.innerHTML = "";
    }

    if (result.detections && result.detections.length > 0) {
      renderSelectedDetection(0);
    } else {
      el.fruitDetails.classList.add("hidden");
      drawBoundingBoxes(result);
    }

    if (!el.historyDrawer.classList.contains("hidden")) {
      loadHistoryAndAnalytics();
    }
  }

  function showImagePreview(src) {
    el.emptyStage.classList.add("hidden");
    el.cameraVideo.classList.add("hidden");
    el.previewImage.src = src;
    el.previewImage.classList.remove("hidden");
    clearOverlay();
  }

  async function runWithSpinner(showSpinner, fn) {
    if (state.isAnalyzing) return;
    state.isAnalyzing = true;
    if (showSpinner) el.scanSpinner.classList.remove("hidden");
    try {
      const result = await fn();
      renderResult(result);
    } catch (err) {
      el.verdictCard.dataset.tone = "none";
      el.verdictTitle.textContent = "Could not check photo";
      el.verdictSummary.textContent = err.message || "Please try another image.";
    } finally {
      state.isAnalyzing = false;
      el.scanSpinner.classList.add("hidden");
    }
  }

  async function handleUploadedFile(file) {
    if (!file) return;
    if (state.mode !== "upload") setInputMode("upload");
    const reader = new FileReader();
    reader.onload = () => showImagePreview(reader.result);
    reader.readAsDataURL(file);
    await runWithSpinner(true, () => Api.analyzeFile(file, true));
  }

  async function refreshCameraList() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const cams = devices.filter((d) => d.kind === "videoinput");
      if (cams.length > 1) {
        el.cameraSelect.classList.remove("hidden");
        el.cameraSelect.innerHTML = cams
          .map((c, i) => `<option value="${c.deviceId}">${c.label || `Camera ${i + 1}`}</option>`)
          .join("");
      } else {
        el.cameraSelect.classList.add("hidden");
      }
    } catch {
      el.cameraSelect.classList.add("hidden");
    }
  }

  async function startCamera() {
    el.cameraError.classList.add("hidden");
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      el.cameraError.textContent = "Camera is not supported in this browser. Please upload a photo instead.";
      el.cameraError.classList.remove("hidden");
      return;
    }

    stopStreamOnly();
    const deviceId = el.cameraSelect.value;
    const constraints = {
      audio: false,
      video: deviceId
        ? { deviceId: { exact: deviceId }, width: { ideal: 1280 }, height: { ideal: 720 } }
        : { facingMode: { ideal: "environment" }, width: { ideal: 1280 }, height: { ideal: 720 } }
    };

    try {
      const stream = await navigator.mediaDevices.getUserMedia(constraints);
      state.stream = stream;
      el.cameraVideo.srcObject = stream;
      el.emptyStage.classList.add("hidden");
      el.previewImage.classList.add("hidden");
      el.cameraVideo.classList.remove("hidden");
      clearOverlay();
      await refreshCameraList();

      if (el.chkAutoScan.checked) scheduleNextAutoScan(350);
    } catch (err) {
      el.cameraError.textContent = `Camera permission needed (${err.message || err.name}). You can still upload a photo anytime.`;
      el.cameraError.classList.remove("hidden");
    }
  }

  function stopStreamOnly() {
    if (state.autoScanTimer) {
      clearTimeout(state.autoScanTimer);
      state.autoScanTimer = null;
    }
    if (state.stream) {
      state.stream.getTracks().forEach((t) => t.stop());
      state.stream = null;
    }
    el.cameraVideo.srcObject = null;
    el.cameraVideo.classList.add("hidden");
  }

  function stopCamera() {
    stopStreamOnly();
    if (el.previewImage.classList.contains("hidden")) {
      el.emptyStage.classList.remove("hidden");
    }
    clearOverlay();
  }

  function captureVideoDataUrl() {
    const video = el.cameraVideo;
    if (!video.videoWidth || !video.videoHeight) return null;
    const offscreen = document.createElement("canvas");
    const scale = Math.min(1, 960 / Math.max(video.videoWidth, video.videoHeight));
    offscreen.width = Math.round(video.videoWidth * scale);
    offscreen.height = Math.round(video.videoHeight * scale);
    offscreen.getContext("2d").drawImage(video, 0, 0, offscreen.width, offscreen.height);
    return offscreen.toDataURL("image/jpeg", 0.88);
  }

  async function scanLiveCameraFrame(saveHistory) {
    if (!state.stream || state.isAnalyzing) return;
    const dataUrl = captureVideoDataUrl();
    if (!dataUrl) return;
    await runWithSpinner(saveHistory, () => Api.analyzeCameraFrame(dataUrl, saveHistory));
  }

  function scheduleNextAutoScan(delayMs = 1100) {
    if (state.autoScanTimer) clearTimeout(state.autoScanTimer);
    if (!state.stream || !el.chkAutoScan.checked) return;
    state.autoScanTimer = setTimeout(async () => {
      await scanLiveCameraFrame(false);
      scheduleNextAutoScan(1100);
    }, delayMs);
  }

  async function loadSamples() {
    try {
      const data = await Api.listSamples();
      const samples = (data.samples || []).filter((s) => s.filename !== "non_pineapple_leaf.jpg");
      el.samplesList.innerHTML = samples
        .map(
          (s) =>
            `<button class="sample-pill" data-sample="${s.filename}">
              ${SAMPLE_SHORT_NAMES[s.filename] || s.title}
            </button>`
        )
        .join("");

      el.samplesList.querySelectorAll(".sample-pill").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const name = btn.dataset.sample;
          if (state.mode !== "upload") setInputMode("upload");
          showImagePreview(`/samples/${encodeURIComponent(name)}`);
          await runWithSpinner(true, () => Api.analyzeSample(name));
        });
      });
    } catch {
      el.samplesList.innerHTML = "";
    }
  }

  async function loadHistoryAndAnalytics() {
    try {
      const [analytics, history] = await Promise.all([Api.getAnalytics(), Api.listHistory(25)]);
      el.kpiTotalScans.textContent = String(analytics.total_scans);
      el.kpiReady.textContent = String(analytics.ready_to_harvest_total);

      const rows = history.scans || [];
      if (!rows.length) {
        el.historyTableBody.innerHTML = `<tr><td colspan="7" class="empty-row">No checks yet.</td></tr>`;
        return;
      }

      const toneMap = {
        READY_TO_HARVEST: "ready",
        ALMOST_READY: "almost",
        UNRIPE: "unripe",
        OVERRIPE: "overripe",
        NOT_PINEAPPLE: "none"
      };
      el.historyTableBody.innerHTML = rows
        .map((r) => {
          const tone = toneMap[r.overall_stage_code] || "none";
          return `
            <tr>
              <td>#${r.id}</td>
              <td>${r.source_type}</td>
              <td>${r.filename}</td>
              <td><span class="stage-pill ${tone}">${r.overall_stage_label}</span></td>
              <td>${Math.round(r.overall_confidence * 100)}%</td>
              <td><a class="chip-btn" href="${Api.getReportUrl(r.id)}" target="_blank" rel="noopener">PDF</a></td>
              <td><button class="btn-danger" data-delete-id="${r.id}">Delete</button></td>
            </tr>
          `;
        })
        .join("");

      el.historyTableBody.querySelectorAll("[data-delete-id]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          await Api.deleteScan(Number(btn.dataset.deleteId));
          loadHistoryAndAnalytics();
        });
      });
    } catch (err) {
      el.historyTableBody.innerHTML = `<tr><td colspan="7" class="empty-row">${err.message}</td></tr>`;
    }
  }

  async function initHealth() {
    try {
      const h = await Api.checkHealth();
      el.engineStatus.classList.remove("offline");
      el.engineStatusText.textContent = h.ai_ready ? "AI Ready" : "Starting AI...";
    } catch {
      el.engineStatus.classList.add("offline");
      el.engineStatusText.textContent = "Server Offline";
    }
  }

  // Events
  el.btnModeUpload.addEventListener("click", () => setInputMode("upload"));
  el.btnModeCamera.addEventListener("click", () => setInputMode("camera"));

  el.btnToggleHistory.addEventListener("click", () => {
    el.historyDrawer.classList.toggle("hidden");
    if (!el.historyDrawer.classList.contains("hidden")) {
      loadHistoryAndAnalytics();
      el.historyDrawer.scrollIntoView({ behavior: "smooth" });
    }
  });
  el.btnCloseHistory.addEventListener("click", () => {
    el.historyDrawer.classList.add("hidden");
  });

  el.fileInput.addEventListener("change", (e) => {
    if (e.target.files && e.target.files[0]) handleUploadedFile(e.target.files[0]);
  });

  ["dragenter", "dragover"].forEach((evt) => {
    el.dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      el.dropzone.classList.add("dragover");
    });
  });

  ["dragleave", "drop"].forEach((evt) => {
    el.dropzone.addEventListener(evt, (e) => {
      e.preventDefault();
      el.dropzone.classList.remove("dragover");
    });
  });

  el.dropzone.addEventListener("drop", (e) => {
    const file = e.dataTransfer && e.dataTransfer.files && e.dataTransfer.files[0];
    if (file) handleUploadedFile(file);
  });

  el.btnStopCamera.addEventListener("click", () => setInputMode("upload"));
  el.btnCaptureSave.addEventListener("click", () => scanLiveCameraFrame(true));
  el.cameraSelect.addEventListener("change", () => {
    if (state.mode === "camera") startCamera();
  });
  el.chkAutoScan.addEventListener("change", () => {
    if (el.chkAutoScan.checked && state.stream) {
      scheduleNextAutoScan(250);
    } else if (state.autoScanTimer) {
      clearTimeout(state.autoScanTimer);
      state.autoScanTimer = null;
    }
  });

  document.querySelectorAll("[data-verify]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!state.lastResult || !state.lastResult.scan_id) return;
      const stage = btn.dataset.verify;
      await Api.submitFeedback(state.lastResult.scan_id, stage, "Verified from UI");
      el.feedbackToast.textContent = "Thanks! Saved your feedback.";
    });
  });

  el.previewImage.addEventListener("load", () => {
    if (state.lastResult) drawBoundingBoxes(state.lastResult);
  });
  window.addEventListener("resize", () => {
    if (state.lastResult) drawBoundingBoxes(state.lastResult);
  });

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  }

  initHealth();
  loadSamples();
})();
