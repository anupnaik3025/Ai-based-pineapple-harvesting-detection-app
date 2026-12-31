/**
 * Typed HTTP API wrapper for PineHarvest Farmer API (with Bearer account session support).
 */
const Api = {
  getToken() {
    return localStorage.getItem("pineharvest_token") || "";
  },

  authHeaders(extra = {}) {
    const token = this.getToken();
    return token ? { ...extra, Authorization: `Bearer ${token}` } : extra;
  },

  async checkHealth() {
    const res = await fetch("/api/health");
    if (!res.ok) throw new Error("Backend unavailable");
    return res.json();
  },

  async loginFarmer({ displayName, farmName, email }) {
    const res = await fetch("/api/auth/farmer", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        display_name: displayName,
        farm_name: farmName,
        email: email || ""
      })
    });
    if (!res.ok) throw new Error("Could not save farmer account");
    return res.json();
  },

  async loginGoogle(idToken, farmName = "My Pineapple Farm") {
    const res = await fetch("/api/auth/google", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id_token: idToken, farm_name: farmName })
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Google sign-in failed");
    }
    return res.json();
  },

  async getMe() {
    const res = await fetch("/api/auth/me", { headers: this.authHeaders() });
    if (!res.ok) return null;
    return res.json();
  },

  async analyzeFile(file, fieldBlock = "Main Field", saveHistory = true) {
    const form = new FormData();
    form.append("file", file);
    form.append("source_type", "upload");
    form.append("field_block", fieldBlock);
    form.append("save_history", String(saveHistory));
    const res = await fetch("/api/analyze/upload", {
      method: "POST",
      headers: this.authHeaders(),
      body: form
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Image analysis failed");
    }
    return res.json();
  },

  async analyzeCameraFrame(imageBase64, fieldBlock = "Main Field", saveHistory = true) {
    const res = await fetch("/api/analyze/camera", {
      method: "POST",
      headers: this.authHeaders({ "Content-Type": "application/json" }),
      body: JSON.stringify({
        image_base64: imageBase64,
        source_type: "camera",
        field_block: fieldBlock,
        save_history: saveHistory
      })
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || "Camera analysis failed");
    }
    return res.json();
  },

  async listHistory(limit = 30) {
    const res = await fetch(`/api/history?limit=${encodeURIComponent(limit)}`, {
      headers: this.authHeaders()
    });
    if (!res.ok) throw new Error("Failed to fetch field log");
    return res.json();
  },

  async deleteScan(scanId) {
    const res = await fetch(`/api/history/${scanId}`, {
      method: "DELETE",
      headers: this.authHeaders()
    });
    if (!res.ok) throw new Error("Could not delete log");
    return res.json();
  },

  async getAnalytics() {
    const res = await fetch("/api/analytics", { headers: this.authHeaders() });
    if (!res.ok) throw new Error("Failed to fetch analytics");
    return res.json();
  },

  getReportUrl(scanId) {
    return `/api/history/${scanId}/report.pdf`;
  },

  async downloadReportPdf(scanId) {
    const res = await fetch(this.getReportUrl(scanId), { headers: this.authHeaders() });
    if (!res.ok) throw new Error("Could not download PDF report");
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `pineapple_scan_${scanId}.pdf`;
    document.body.appendChild(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
};
