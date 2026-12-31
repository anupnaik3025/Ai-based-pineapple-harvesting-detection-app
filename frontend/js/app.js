/**
 * AnanasAI Frontend Application
 * Handles photo upload, live camera stream + auto-scan, bounding-box HUD rendering,
 * multi-pineapple inspection, sample gallery, scan history, and verification feedback.
 */
(() => {
  const STAGE_COLORS = {
    ready: "#22c55e",
    almost: "#facc15",
    unripe: "#2dd4bf",
    overripe: "#fb923c",
    none: "#94a3b8"
  };

  const STAGE_LABELS = {
    UNRIPE: "Not Ready (Unripe)",
    ALMOST_READY: "Almost Ready",
    READY_TO_HARVEST: "Ready to Harvest",
    OVERRIPE: "Overripe"
  };

  const state = {
    mode: "upload",
    stream: null,
    autoScanEnabled: false,
    autoScanTimer: null,
    isAnalyzing: false,
    lastResult: null,
    selectedDetectionIdx: 0
  };

  // DOM References
  const el = {
    engineStatus: document.getElementById("engineStatus"),
    engineStatusText: document.getElementById("engineStatusText"),
    navTabs: document.querySelectorAll(".nav-tab"),
    views: document.querySelectorAll(".view"),
    btnModeUpload: document.getElementById("btnModeUpload"),
    btnModeCamera: document.getElementById("btnModeCamera"),
    inputHintPill: document.getElementById("inputHintPill"),
    uploadControls: document.getElementById("uploadControls"),
    cameraControls: document.getElementById("cameraControls"),
    dropzone: document.getElementById("dropzone"),
    fileInput: document.getElementById("fileInput"),
    cameraSelect: document.getElementById("cameraSelect"),
    btnStartCamera: document.getElementById("btnStartCamera"),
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
    verdictTitle: document.getElementById("verdictTitle"),
    verdictSummary: document.getElementById("verdictSummary"),
    statCount: document.getElementById("statCount"),
    statReady: document.getElementById("statReady"),
    statConf: document.getElementById("statConf"),
    detectionTabsWrap: document.getElementById("detectionTabsWrap"),
    detectionTabs: document.getElementById("detectionTabs"),
    fruitDetails: document.getElementById("fruitDetails"),
    decisionPill: document.getElementById("decisionPill"),
    probBars: document.getElementById("probBars"),
    metricYellowing: document.getElementById("metricYellowing"),
    metricGreen: document.getElementById("metricGreen"),
    metricAmber: document.getElementById("metricAmber"),
    metricCrown: document.getElementById("metricCrown"),
    metricMaturityIdx: document.getElementById("metricMaturityIdx"),
    barTopGold: document.getElementById("barTopGold"),
    barMidGold: document.getElementById("barMidGold"),
    barBaseGold: document.getElementById("barBaseGold"),
    valTopGold: document.getElementById("valTopGold"),
    valMidGold: document.getElementById("valMidGold"),
    valBaseGold: document.getElementById("valBaseGold"),
    textHarvestWindow: document.getElementById("textHarvestWindow"),
    textExplanation: document.getElementById("textExplanation"),
    textStorage: document.getElementById("textStorage"),
    scanActions: document.getElementById("scanActions"),
    btnDownloadPdf: document.getElementById("btnDownloadPdf"),
    feedbackToast: document.getElementById("feedbackToast"),
    btnRefreshHistory: document.getElementById("btnRefreshHistory"),
    historyTableBody: document.getElementById("historyTableBody"),
    kpiTotalScans: document.getElementById("kpiTotalScans"),
    kpiPineapples: document.getElementById("kpiPineapples"),
    kpiReady: document.getElementById("kpiReady"),
    kpiRejections: document.getElementById("kpiRejections"),
    kpiLatency: document.getElementById("kpiLatency")
  };

  function setActiveView(viewName) {
    el.navTabs.forEach((btn) => {
      btn.classList.toggle("active", btn.dataset.view === viewName);
    });
    el.views.forEach((section) => {
      section.classList.toggle("active", section.id === `view-${viewName}`);
    });
    if (viewName === "history") {
      loadHistoryAndAnalytics();
    }
  }

  function setInputMode(mode) {
    state.mode = mode;
    el.btnModeUpload.classList.toggle("active", mode === "upload");
    el.btnModeCamera.classList.toggle("active", mode === "camera");
    el.uploadControls.classList.toggle("hidden", mode !== "upload");
    el.cameraControls.classList.toggle("hidden", mode !== "camera");
    el.inputHintPill.textContent = mode === "camera"
      ? "Real-time Camera Stream"
      : "Photo + AI Bounding Box";

    if (mode === "upload") {
      stopCamera();
    } else {
      refreshCameraList();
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
    if (!srcW || !srcH) {
      return { x: 0, y: 0, width: boxW, height: boxH };
    }
    const scale = Math.min(boxW / srcW, boxH / srcH);
    const width = srcW * scale;
    const height = srcH * scale;
    return {
      x: (boxW - width) / 2,
      y: (boxH - height) / 2,
      width,
      height
    };
  }

  function drawBoundingBoxes(result) {
    const canvas = el.overlayCanvas;
    canvas.width = el.stageFrame.clientWidth;
    canvas.height = el.stageFrame.clientHeight;
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    if (!result || !result.detections || result.detections.length === 0) {
      return;
    }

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
      if (!isSelected) ctx.globalAlpha = 0.72;
      ctx.strokeRect(bx, by, bw, bh);

      // Corner accents
      const corner = Math.min(18, bw * 0.2, bh * 0.2);
      ctx.lineWidth = isSelected ? 5 : 3;
      ctx.beginPath();
      ctx.moveTo(bx, by + corner);
      ctx.lineTo(bx, by);
      ctx.lineTo(bx + corner, by);
      ctx.moveTo(bx + bw - corner, by);
      ctx.lineTo(bx + bw, by);
      ctx.lineTo(bx + bw, by + corner);
      ctx.moveTo(bx, by + bh - corner);
      ctx.lineTo(bx, by + bh);
      ctx.lineTo(bx + corner, by + bh);
      ctx.moveTo(bx + bw - corner, by + bh);
      ctx.lineTo(bx + bw, by + bh);
      ctx.lineTo(bx + bw, by + bh - corner);
      ctx.stroke();

      // Label tag
      const label = `#${det.detection_id} ${det.stage_label} (${Math.round(det.ripeness_confidence * 100)}%)`;
      ctx.font = "bold 12px -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif";
      const textW = ctx.measureText(label).width;
      const tagW = textW + 14;
      const tagH = 22;
      const tagX = Math.max(4, Math.min(bx, canvas.width - tagW - 4));
      const tagY = by > 28 ? by - tagH - 4 : by + 6;

      ctx.fillStyle = "rgba(4, 13, 10, 0.86)";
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

    // Update active tab
    el.detectionTabs.querySelectorAll(".det-tab").forEach((btn, i) => {
      btn.classList.toggle("active", i === idx);
    });

    el.decisionPill.textContent = det.harvest_decision.replace(/_/g, " ");

    // 4-stage probability bars
    const order = [
      { key: "UNRIPE", cls: "unripe" },
      { key: "ALMOST_READY", cls: "almost" },
      { key: "READY_TO_HARVEST", cls: "ready" },
      { key: "OVERRIPE", cls: "overripe" }
    ];
    el.probBars.innerHTML = order
      .map(({ key, cls }) => {
        const pct = Math.round((det.stage_probabilities[key] || 0) * 100);
        return `
          <div class="prob-row">
            <span>${STAGE_LABELS[key]}</span>
            <div class="bar-track"><div class="bar-fill ${cls}" style="width:${pct}%"></div></div>
            <strong>${pct}%</strong>
          </div>
        `;
      })
      .join("");

    const bot = det.botanical;
    el.metricYellowing.textContent = `${bot.yellowing_pct.toFixed(1)}%`;
    el.metricGreen.textContent = `${bot.green_shell_pct.toFixed(1)}%`;
    el.metricAmber.textContent = `${bot.amber_brown_pct.toFixed(1)}%`;
    el.metricCrown.textContent = `${bot.crown_freshness_pct.toFixed(0)}%`;
    el.metricMaturityIdx.textContent = `Maturity Index: ${bot.maturity_index.toFixed(0)} / 100`;

    el.barTopGold.style.width = `${Math.min(100, bot.top_golden_pct)}%`;
    el.barMidGold.style.width = `${Math.min(100, bot.mid_golden_pct)}%`;
    el.barBaseGold.style.width = `${Math.min(100, bot.base_golden_pct)}%`;
    el.valTopGold.textContent = `${bot.top_golden_pct.toFixed(0)}%`;
    el.valMidGold.textContent = `${bot.mid_golden_pct.toFixed(0)}%`;
    el.valBaseGold.textContent = `${bot.base_golden_pct.toFixed(0)}%`;

    el.textHarvestWindow.textContent = det.harvest_window;
    el.textExplanation.textContent = det.explanation;
    el.textStorage.textContent = det.storage_guidance;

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
    el.latencyBadge.textContent = `${Math.round(result.inference_ms)} ms`;
    el.verdictTitle.textContent = result.overall_stage_label;
    el.verdictSummary.textContent = result.summary;
    el.statCount.textContent = String(result.pineapple_count);
    el.statReady.textContent = String(result.ready_count);
    el.statConf.textContent = `${Math.round(result.overall_confidence * 100)}%`;

    if (result.detections && result.detections.length > 1) {
      el.detectionTabsWrap.classList.remove("hidden");
      el.detectionTabs.innerHTML = result.detections
        .map(
          (d, i) =>
            `<button class="det-tab ${i === 0 ? "active" : ""}" data-idx="${i}">
              Fruit #${d.detection_id} &bull; ${d.stage_label}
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
      if (result.scan_id) {
        el.scanActions.classList.remove("hidden");
      }
      drawBoundingBoxes(result);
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
      el.verdictTitle.textContent = "Inspection Error";
      el.verdictSummary.textContent = err.message || "Analysis failed.";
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

  // Camera Handling
  async function refreshCameraList() {
    if (!navigator.mediaDevices || !navigator.mediaDevices.enumerateDevices) return;
    try {
      const devices = await navigator.mediaDevices.enumerateDevices();
      const cams = devices.filter((d) => d.kind === "videoinput");
      el.cameraSelect.innerHTML = cams.length
        ? cams
            .map(
              (c, idx) =>
                `<option value="${c.deviceId}">${c.label || `Camera ${idx + 1}`}</option>`
            )
            .join("")
        : `<option value="">Default Camera</option>`;
    } catch {
      el.cameraSelect.innerHTML = `<option value="">Default Camera</option>`;
    }
  }

  async function startCamera() {
    el.cameraError.classList.add("hidden");
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      el.cameraError.textContent = "Camera access requires a modern browser on localhost or HTTPS. Use Photo Upload instead.";
      el.cameraError.classList.remove("hidden");
      return;
    }

    stopCamera();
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
      el.btnStartCamera.classList.add("hidden");
      el.btnStopCamera.classList.remove("hidden");
      el.btnCaptureSave.classList.remove("hidden");
      clearOverlay();
      await refreshCameraList();

      if (el.chkAutoScan.checked) {
        scheduleNextAutoScan(300);
      }
    } catch (err) {
      el.cameraError.textContent = `Could not access camera (${err.message || err.name}). Please grant permission or upload a photo.`;
      el.cameraError.classList.remove("hidden");
    }
  }

  function stopCamera() {
    state.autoScanEnabled = false;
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
    el.btnStartCamera.classList.remove("hidden");
    el.btnStopCamera.classList.add("hidden");
    el.btnCaptureSave.classList.add("hidden");
    if (el.previewImage.classList.contains("hidden")) {
      el.emptyStage.classList.remove("hidden");
    }
    clearOverlay();
  }

  function captureVideoDataUrl() {
    const video = el.cameraVideo;
    if (!video.videoWidth || !video.videoHeight) return null;
    const offscreen = document.createElement("canvas");
    const maxDim = 960;
    const scale = Math.min(1, maxDim / Math.max(video.videoWidth, video.videoHeight));
    offscreen.width = Math.round(video.videoWidth * scale);
    offscreen.height = Math.round(video.videoHeight * scale);
    const ctx = offscreen.getContext("2d");
    ctx.drawImage(video, 0, 0, offscreen.width, offscreen.height);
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

  // Samples & History
  async function loadSamples() {
    try {
      const data = await Api.listSamples();
      const samples = data.samples || [];
      el.samplesList.innerHTML = samples
        .map(
          (s) => `
          <button class="sample-card" data-sample="${s.filename}" title="${s.title}">
            <img src="${s.url}" alt="${s.title}" loading="lazy" />
            <span>${s.title}</span>
          </button>
        `
        )
        .join("");

      el.samplesList.querySelectorAll(".sample-card").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const name = btn.dataset.sample;
          if (state.mode !== "upload") setInputMode("upload");
          showImagePreview(`/samples/${encodeURIComponent(name)}`);
          await runWithSpinner(true, () => Api.analyzeSample(name));
        });
      });
    } catch {
      el.samplesList.innerHTML = `<span class="samples-sub">No built-in samples available.</span>`;
    }
  }

  async function loadHistoryAndAnalytics() {
    try {
      const [analytics, history] = await Promise.all([Api.getAnalytics(), Api.listHistory(40)]);
      el.kpiTotalScans.textContent = String(analytics.total_scans);
      el.kpiPineapples.textContent = String(analytics.pineapples_detected_total);
      el.kpiReady.textContent = String(analytics.ready_to_harvest_total);
      el.kpiRejections.textContent = String(analytics.non_pineapple_rejections);
      el.kpiLatency.textContent = `${analytics.avg_inference_ms} ms`;

      const rows = history.scans || [];
      if (!rows.length) {
        el.historyTableBody.innerHTML = `<tr><td colspan="9" class="empty-row">No inspections recorded yet.</td></tr>`;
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
              <td>${r.created_at.replace("T", " ").slice(0, 19)}</td>
              <td>${r.source_type}</td>
              <td>${r.filename}</td>
              <td><span class="stage-pill ${tone}">${r.overall_stage_label}</span></td>
              <td>${r.pineapple_count} (${r.ready_count})</td>
              <td>${Math.round(r.overall_confidence * 100)}%</td>
              <td>${r.verified_stage || "—"}</td>
              <td>
                <a class="btn-chip" href="${Api.getReportUrl(r.id)}" target="_blank" rel="noopener">PDF</a>
                <button class="btn-danger" data-delete-id="${r.id}">Delete</button>
              </td>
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
      el.historyTableBody.innerHTML = `<tr><td colspan="9" class="empty-row">${err.message}</td></tr>`;
    }
  }

  async function initHealth() {
    try {
      const h = await Api.checkHealth();
      el.engineStatus.classList.remove("offline");
      el.engineStatusText.textContent = h.ai_ready ? "Offline Vision AI Ready" : "AI Warming Up";
    } catch {
      el.engineStatus.classList.add("offline");
      el.engineStatusText.textContent = "Backend Offline";
    }
  }

  // Event Listeners
  el.navTabs.forEach((btn) => {
    btn.addEventListener("click", () => setActiveView(btn.dataset.view));
  });

  el.btnModeUpload.addEventListener("click", () => setInputMode("upload"));
  el.btnModeCamera.addEventListener("click", () => setInputMode("camera"));

  el.fileInput.addEventListener("change", (e) => {
    if (e.target.files && e.target.files[0]) {
      handleUploadedFile(e.target.files[0]);
    }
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

  el.btnStartCamera.addEventListener("click", startCamera);
  el.btnStopCamera.addEventListener("click", stopCamera);
  el.btnCaptureSave.addEventListener("click", () => scanLiveCameraFrame(true));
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
      await Api.submitFeedback(state.lastResult.scan_id, stage, "Verified from scanner UI");
      el.feedbackToast.textContent = `Saved verification: ${STAGE_LABELS[stage] || stage}`;
    });
  });

  el.btnRefreshHistory.addEventListener("click", loadHistoryAndAnalytics);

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
