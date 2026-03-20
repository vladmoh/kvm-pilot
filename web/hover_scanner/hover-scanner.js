(function () {
  "use strict";

  const API_ROOT = "/api/hover-scanner";
  const POLL_INTERVAL_MS = 2000;
  let pollTimer = null;
  let lastLoggedPhase = null;
  let lastLoggedScanning = null;

  const elements = {
    kvmdBaseUrl: document.getElementById("kvmd-base-url"),
    kvmdUsername: document.getElementById("kvmd-username"),
    kvmdPassword: document.getElementById("kvmd-password"),
    stepSize: document.getElementById("step-size"),
    hoverSettleMs: document.getElementById("hover-settle-ms"),
    movementSteps: document.getElementById("movement-steps"),
    movementStepDelayMs: document.getElementById("movement-step-delay-ms"),
    movementJitterPx: document.getElementById("movement-jitter-px"),
    cursorMaskRadiusPx: document.getElementById("cursor-mask-radius-px"),
    pixelDiffThreshold: document.getElementById("pixel-diff-threshold"),
    minChangedPixels: document.getElementById("min-changed-pixels"),
    edgeMarginPx: document.getElementById("edge-margin-px"),
    maxPoints: document.getElementById("max-points"),
    discoveriesDir: document.getElementById("discoveries-dir"),
    saveSettings: document.getElementById("save-settings"),
    loadSettings: document.getElementById("load-settings"),
    testKvmd: document.getElementById("test-kvmd"),
    refreshStatus: document.getElementById("refresh-status"),
    startScan: document.getElementById("start-scan"),
    stopScan: document.getElementById("stop-scan"),
    statusLog: document.getElementById("status-log"),
    resultJson: document.getElementById("result-json")
  };

  function log(message) {
    elements.statusLog.textContent += `[${new Date().toISOString()}] ${message}\n`;
    elements.statusLog.scrollTop = elements.statusLog.scrollHeight;
  }

  function readSettings() {
    const rawMaxPoints = elements.maxPoints.value.trim();
    const payload = {
      kvmd_base_url: elements.kvmdBaseUrl.value.trim(),
      kvmd_username: elements.kvmdUsername.value.trim(),
      step_size: Number(elements.stepSize.value),
      hover_settle_ms: Number(elements.hoverSettleMs.value),
      movement_steps: Number(elements.movementSteps.value),
      movement_step_delay_ms: Number(elements.movementStepDelayMs.value),
      movement_jitter_px: Number(elements.movementJitterPx.value),
      cursor_mask_radius_px: Number(elements.cursorMaskRadiusPx.value),
      pixel_diff_threshold: Number(elements.pixelDiffThreshold.value),
      min_changed_pixels: Number(elements.minChangedPixels.value),
      edge_margin_px: Number(elements.edgeMarginPx.value),
      max_points: rawMaxPoints === "" ? 0 : Number(rawMaxPoints),
      discoveries_dir: elements.discoveriesDir.value.trim()
    };
    if (elements.kvmdPassword.value !== "") {
      payload.kvmd_password = elements.kvmdPassword.value;
    }
    return payload;
  }

  function applySettings(settings) {
    if (!settings) return;
    if (settings.kvmd_base_url) elements.kvmdBaseUrl.value = settings.kvmd_base_url;
    if (settings.kvmd_username) elements.kvmdUsername.value = settings.kvmd_username;
    if (settings.kvmd_password) elements.kvmdPassword.value = settings.kvmd_password;
    if (settings.step_size !== undefined) elements.stepSize.value = String(settings.step_size);
    if (settings.hover_settle_ms !== undefined) elements.hoverSettleMs.value = String(settings.hover_settle_ms);
    if (settings.movement_steps !== undefined) elements.movementSteps.value = String(settings.movement_steps);
    if (settings.movement_step_delay_ms !== undefined) elements.movementStepDelayMs.value = String(settings.movement_step_delay_ms);
    if (settings.movement_jitter_px !== undefined) elements.movementJitterPx.value = String(settings.movement_jitter_px);
    if (settings.cursor_mask_radius_px !== undefined) elements.cursorMaskRadiusPx.value = String(settings.cursor_mask_radius_px);
    if (settings.pixel_diff_threshold !== undefined) elements.pixelDiffThreshold.value = String(settings.pixel_diff_threshold);
    if (settings.min_changed_pixels !== undefined) elements.minChangedPixels.value = String(settings.min_changed_pixels);
    if (settings.edge_margin_px !== undefined) elements.edgeMarginPx.value = String(settings.edge_margin_px);
    if (settings.max_points !== undefined) elements.maxPoints.value = settings.max_points === 0 ? "" : String(settings.max_points);
    if (settings.discoveries_dir) elements.discoveriesDir.value = settings.discoveries_dir;
  }

  async function apiRequest(path, options) {
    const response = await fetch(`${API_ROOT}${path}`, Object.assign({ credentials: "same-origin" }, options || {}));
    if (!response.ok) {
      const text = await response.text().catch(() => "");
      throw new Error(`${response.status} ${text}`.trim());
    }
    return response.json();
  }

  async function loadSettings() {
    const payload = await apiRequest("/settings");
    applySettings(payload.result);
    log("Loaded settings from the KVM.");
    elements.resultJson.textContent = JSON.stringify(payload, null, 2);
  }

  async function saveSettings() {
    const payload = await apiRequest("/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(readSettings())
    });
    elements.resultJson.textContent = JSON.stringify(payload, null, 2);
    log("Saved settings on the KVM.");
  }

  async function refreshStatus() {
    const payload = await apiRequest("/status");
    elements.resultJson.textContent = JSON.stringify(payload, null, 2);
    const result = payload.result || {};
    const phase = result.current_status && result.current_status.phase ? result.current_status.phase : "unknown";
    const scanning = Boolean(result.scanning);
    elements.stopScan.disabled = !scanning;
    const shouldLog =
      phase !== "idle" ||
      scanning ||
      phase !== lastLoggedPhase ||
      scanning !== lastLoggedScanning;
    if (shouldLog && !(phase === "idle" && scanning === false && lastLoggedPhase === "idle" && lastLoggedScanning === false)) {
      log(`Status refreshed: phase=${phase}, scanner_running=${scanning}`);
    }
    lastLoggedPhase = phase;
    lastLoggedScanning = scanning;
  }

  async function startScan() {
    await saveSettings();
    const payload = await apiRequest("/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({})
    });
    elements.resultJson.textContent = JSON.stringify(payload, null, 2);
    log("Hover scan started.");
  }

  async function stopScan() {
    const payload = await apiRequest("/stop", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
    elements.resultJson.textContent = JSON.stringify(payload, null, 2);
    log("Stop requested.");
  }

  async function testKvmd() {
    const payload = await apiRequest("/health");
    elements.resultJson.textContent = JSON.stringify(payload, null, 2);
    log(`Controller health checked. pid=${payload.result.process.pid}`);
  }

  function startPolling() {
    if (pollTimer !== null) {
      window.clearInterval(pollTimer);
    }
    pollTimer = window.setInterval(function () {
      refreshStatus().catch(function (error) {
        log(`Status poll failed: ${String(error)}`);
      });
    }, POLL_INTERVAL_MS);
  }

  elements.saveSettings.addEventListener("click", function () {
    saveSettings().catch((error) => log(String(error)));
  });
  elements.loadSettings.addEventListener("click", function () {
    loadSettings().catch((error) => log(String(error)));
  });
  elements.testKvmd.addEventListener("click", function () {
    testKvmd().catch((error) => log(String(error)));
  });
  elements.refreshStatus.addEventListener("click", function () {
    refreshStatus().catch((error) => log(String(error)));
  });
  elements.startScan.addEventListener("click", function () {
    startScan().catch((error) => log(String(error)));
  });
  elements.stopScan.addEventListener("click", function () {
    stopScan().catch((error) => log(String(error)));
  });

  elements.stopScan.disabled = true;
  loadSettings().catch((error) => log(String(error)));
  refreshStatus().catch((error) => log(String(error)));
  startPolling();
})();
