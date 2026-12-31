/**
 * PineHarvest Web Companion — Farmer-focused UI with Splash Screen & Account Linking.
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
    HARVEST_IMMEDIATELY_PROCESS: "PICK FOR JUICE NOW",
    NO_FRUIT: "NOT A PINEAPPLE"
  };

  const SCALE_PERCENT = {
    UNRIPE: "12.5%",
    ALMOST_READY: "37.5%",
    READY_TO_HARVEST: "62.5%",
    OVERRIPE: "87.5%"
  };

  const state = {
    mode: "upload",
    stream: null,
    autoScanTimer: null,
    isAnalyzing: false,
    lastResult: null,
    selectedDetectionIdx: 0,
    user: null,
    googleClientId: ""
  };

  const el = {
    splashScreen: document.getElementById("splashScreen"),
    splashBar: document.getElementById("splashBar"),
    splashStatus: document.getElementById("splashStatus"),
    farmSubtitle: document.getElementById("farmSubtitle"),
    btnOpenHistory: document.getElementById("btnOpenHistory"),
    btnDownloadApk: document.getElementById("btnDownloadApk"),
    btnCloseHistory: document.getElementById("btnCloseHistory"),
    historyDrawer: document.getElementById("historyDrawer"),
    btnAccount: document.getElementById("btnAccount"),
    accountAvatar: document.getElementById("accountAvatar"),
    accountLabel: document.getElementById("accountLabel"),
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
    verdictCard: document.getElementById("verdictCard"),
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
    btnDownloadPdf: document.getElementById("btnDownloadPdf"),
    historyTableBody: document.getElementById("historyTableBody"),
    kpiTotalScans: document.getElementById("kpiTotalScans"),
    kpiReady: document.getElementById("kpiReady"),
    accountModal: document.getElementById("accountModal"),
    btnCloseModal: document.getElementById("btnCloseModal"),
    accountStatusDesc: document.getElementById("accountStatusDesc"),
    googleBtnWrap: document.getElementById("googleBtnWrap"),
    googleSignInDiv: document.getElementById("googleSignInDiv"),
    farmerAuthForm: document.getElementById("farmerAuthForm"),
    inputFarmerName: document.getElementById("inputFarmerName"),
    inputFarmName: document.getElementById("inputFarmName"),
    inputFarmerEmail: document.getElementById("inputFarmerEmail"),
    btnSignOut: document.getElementById("btnSignOut"),
    authNote: document.getElementById("authNote")
  };

  function setInputMode(mode) {
    state.mode = mode;
    el.btnModeUpload.classList.toggle("active", mode === "upload");
    el.btnModeCamera.classList.toggle("active", mode === "camera");
    el.uploadControls.classList.toggle("hidden", mode !== "upload");
    el.cameraControls.classList.toggle("hidden", mode !== "camera");
    if (mode === "upload") stopCamera();
    else startCamera();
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
      if (!isSelected) ctx.globalAlpha = 0.72;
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

    if (res.scan_id) {
      el.btnDownloadPdf.classList.remove("hidden");
      el.btnDownloadPdf.onclick = (e) => {
        e.preventDefault();
        Api.downloadReportPdf(res.scan_id).catch(() => undefined);
      };
    } else {
      el.btnDownloadPdf.classList.add("hidden");
    }
    drawBoundingBoxes(res);
  }

  function renderResult(result) {
    state.lastResult = result;
    state.selectedDetectionIdx = 0;

    el.verdictCard.dataset.tone = result.overall_badge_tone || "none";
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
              Pineapple #${d.detection_id}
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
      el.verdictTitle.textContent = "Could not inspect photo";
      el.verdictSummary.textContent = err.message || "Please try another photo.";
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
    await runWithSpinner(true, () => Api.analyzeFile(file, "Main Field", true));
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
      el.cameraError.textContent = "Camera is unavailable here. Please upload a gallery photo.";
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
      el.cameraError.textContent = `Camera permission needed (${err.message || err.name}).`;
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
    await runWithSpinner(saveHistory, () => Api.analyzeCameraFrame(dataUrl, "Main Field", saveHistory));
  }

  function scheduleNextAutoScan(delayMs = 1100) {
    if (state.autoScanTimer) clearTimeout(state.autoScanTimer);
    if (!state.stream || !el.chkAutoScan.checked) return;
    state.autoScanTimer = setTimeout(async () => {
      await scanLiveCameraFrame(false);
      scheduleNextAutoScan(1100);
    }, delayMs);
  }

  // --- Farmer Account & Google Sign-In ---
  function renderAccountHeader() {
    if (state.user) {
      el.accountLabel.textContent = state.user.display_name;
      el.farmSubtitle.textContent = state.user.farm_name || "Farmer Field Companion";
      if (state.user.avatar_url) {
        el.accountAvatar.innerHTML = `<img src="${state.user.avatar_url}" alt="${state.user.display_name}" />`;
      } else {
        el.accountAvatar.textContent = state.user.display_name.slice(0, 1).toUpperCase();
      }
      el.inputFarmerName.value = state.user.display_name;
      el.inputFarmName.value = state.user.farm_name;
      el.inputFarmerEmail.value = state.user.email || "";
      el.btnSignOut.classList.remove("hidden");
      el.accountStatusDesc.textContent = state.user.auth_provider === "google"
        ? `Linked to Google Account (${state.user.email})`
        : `Signed in as ${state.user.display_name} (${state.user.farm_name})`;
    } else {
      el.accountLabel.textContent = "Sign In";
      el.farmSubtitle.textContent = "Farmer Field Companion";
      el.accountAvatar.textContent = "F";
      el.btnSignOut.classList.add("hidden");
      el.accountStatusDesc.textContent = "Link your Google account or save your farmer profile so your field logs stay personal.";
    }
  }

  function initGoogleButton() {
    if (!state.googleClientId || !window.google || !window.google.accounts) {
      el.googleBtnWrap.classList.add("hidden");
      return;
    }
    el.googleBtnWrap.classList.remove("hidden");
    window.google.accounts.id.initialize({
      client_id: state.googleClientId,
      callback: async (response) => {
        try {
          const auth = await Api.loginGoogle(
            response.credential,
            el.inputFarmName.value.trim() || "My Pineapple Farm"
          );
          localStorage.setItem("pineharvest_token", auth.token);
          state.user = auth.user;
          renderAccountHeader();
          el.authNote.textContent = "Google account linked!";
        } catch (err) {
          el.authNote.textContent = err.message;
        }
      }
    });
    window.google.accounts.id.renderButton(el.googleSignInDiv, {
      theme: "filled_black",
      size: "large",
      width: 320
    });
  }

  async function loadHistoryAndAnalytics() {
    try {
      const [analytics, history] = await Promise.all([Api.getAnalytics(), Api.listHistory(25)]);
      el.kpiTotalScans.textContent = String(analytics.total_scans);
      el.kpiReady.textContent = String(analytics.ready_to_harvest_total);

      const rows = history.scans || [];
      if (!rows.length) {
        el.historyTableBody.innerHTML = `<tr><td colspan="6" class="empty-row">No field checks recorded yet.</td></tr>`;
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
              <td><span class="stage-pill ${tone}">${r.overall_stage_label}</span></td>
              <td>${Math.round(r.overall_confidence * 100)}%</td>
              <td><button class="chip-btn" data-pdf-id="${r.id}">PDF</button></td>
              <td><button class="btn-danger" data-delete-id="${r.id}">Delete</button></td>
            </tr>
          `;
        })
        .join("");

      el.historyTableBody.querySelectorAll("[data-pdf-id]").forEach((btn) => {
        btn.addEventListener("click", () => {
          Api.downloadReportPdf(Number(btn.dataset.pdfId)).catch(() => undefined);
        });
      });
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

  async function bootApp() {
    el.splashBar.style.width = "65%";
    try {
      const [health, me] = await Promise.all([Api.checkHealth(), Api.getMe()]);
      state.googleClientId = health.google_client_id || "";
      if (health.apk_available && el.btnDownloadApk) {
        el.btnDownloadApk.classList.remove("hidden");
      }
      if (me && me.user) state.user = me.user;
      renderAccountHeader();
      initGoogleButton();
      el.splashBar.style.width = "100%";
      el.splashStatus.textContent = "Ready for field scanning!";
    } catch {
      el.splashBar.style.width = "100%";
      el.splashStatus.textContent = "Offline mode";
    }
    setTimeout(() => {
      el.splashScreen.classList.add("fade-out");
    }, 550);
  }

  // Events
  el.btnModeUpload.addEventListener("click", () => setInputMode("upload"));
  el.btnModeCamera.addEventListener("click", () => setInputMode("camera"));

  el.btnOpenHistory.addEventListener("click", () => {
    el.historyDrawer.classList.toggle("hidden");
    if (!el.historyDrawer.classList.contains("hidden")) {
      loadHistoryAndAnalytics();
      el.historyDrawer.scrollIntoView({ behavior: "smooth" });
    }
  });
  el.btnCloseHistory.addEventListener("click", () => el.historyDrawer.classList.add("hidden"));

  el.btnAccount.addEventListener("click", () => {
    el.authNote.textContent = "";
    el.accountModal.classList.remove("hidden");
    initGoogleButton();
  });
  el.btnCloseModal.addEventListener("click", () => el.accountModal.classList.add("hidden"));

  el.farmerAuthForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const auth = await Api.loginFarmer({
        displayName: el.inputFarmerName.value.trim(),
        farmName: el.inputFarmName.value.trim(),
        email: el.inputFarmerEmail.value.trim()
      });
      localStorage.setItem("pineharvest_token", auth.token);
      state.user = auth.user;
      renderAccountHeader();
      el.authNote.textContent = "Account saved!";
      setTimeout(() => el.accountModal.classList.add("hidden"), 450);
    } catch (err) {
      el.authNote.textContent = err.message;
    }
  });

  el.btnSignOut.addEventListener("click", () => {
    localStorage.removeItem("pineharvest_token");
    state.user = null;
    renderAccountHeader();
    el.accountModal.classList.add("hidden");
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
    if (el.chkAutoScan.checked && state.stream) scheduleNextAutoScan(250);
    else if (state.autoScanTimer) {
      clearTimeout(state.autoScanTimer);
      state.autoScanTimer = null;
    }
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

  bootApp();
})();
