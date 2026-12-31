/**
 * Typed HTTP API wrapper for AnanasAI FastAPI backend.
 */
const Api = {
  async checkHealth() {
    const res = await fetch("/api/health");
    if (!res.ok) throw new Error("Backend unavailable");
    return res.json();
  },

  async listSamples() {
    const res = await fetch("/api/samples");
    if (!res.ok) throw new Error("Failed to load sample images");
    return res.json();
  },

  async analyzeFile(file, saveHistory = true) {
    const form = new FormData();
    form.append("file", file);
    form.append("source_type", "upload");
    form.append("save_history", String(saveHistory));
    const res = await fetch("/api/analyze/upload", {
      method: "POST",
      body: form
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Image analysis failed");
    }
    return res.json();
  },

  async analyzeCameraFrame(imageBase64, saveHistory = true) {
    const res = await fetch("/api/analyze/camera", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        image_base64: imageBase64,
        source_type: "camera",
        save_history: saveHistory
      })
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Camera analysis failed");
    }
    return res.json();
  },

  async analyzeSample(sampleName) {
    const res = await fetch(`/api/analyze/sample/${encodeURIComponent(sampleName)}`, {
      method: "POST"
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Sample analysis failed");
    }
    return res.json();
  },

  async listHistory(limit = 30) {
    const res = await fetch(`/api/history?limit=${encodeURIComponent(limit)}`);
    if (!res.ok) throw new Error("Failed to fetch scan history");
    return res.json();
  },

  async getScan(scanId) {
    const res = await fetch(`/api/history/${scanId}`);
    if (!res.ok) throw new Error("Scan not found");
    return res.json();
  },

  async submitFeedback(scanId, verifiedStage, notes = "") {
    const res = await fetch(`/api/history/${scanId}/feedback`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ verified_stage: verifiedStage, notes })
    });
    if (!res.ok) throw new Error("Could not save verification feedback");
    return res.json();
  },

  async deleteScan(scanId) {
    const res = await fetch(`/api/history/${scanId}`, { method: "DELETE" });
    if (!res.ok) throw new Error("Could not delete scan");
    return res.json();
  },

  async getAnalytics() {
    const res = await fetch("/api/analytics");
    if (!res.ok) throw new Error("Failed to fetch analytics");
    return res.json();
  },

  getReportUrl(scanId) {
    return `/api/history/${scanId}/report.pdf`;
  }
};
