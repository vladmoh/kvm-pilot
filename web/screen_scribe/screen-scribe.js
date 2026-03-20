(function () {
  "use strict";

  const SETTINGS_API_PATH = "/api/screen-scribe/settings";
  const SCREEN_SCRIBE_API_ROOT = "/api/screen-scribe";
  const HOVER_API_ROOT = "/api/hover-scanner";
  const RUN_LOCK_KEY = "screen-scribe-admin-run-lock-v1";
  const STOP_KEY = "screen-scribe-admin-stop-v1";
  const LOCK_TTL_MS = 30 * 60 * 1000;
  const EXECUTION_LEAD_TIME_MS = 5000;
  const HOVER_SCAN_COVERAGE_RATIO = 0.1;
  const LINE_VERIFY_RETRY_DELAY_MS = 1000;
  const SCREEN_SETTLE_DELAY_MS = 700;
  const MAX_LINE_VERIFY_ATTEMPTS = 3;
  const MAX_PRINT_CHUNK_CHARS = 5;
  let activeRunToken = null;
  let hoverPollTimer = null;
  let screenScribePollTimer = null;
  let lastHoverLoggedPhase = null;
  let lastHoverLoggedScanning = null;
  let lastScreenScribeLoggedPhase = null;
  let workflowActionPending = false;
  const DEFAULTS = {
    openaiApiKey: "",
    openaiModel: "gpt-4.1-mini",
    wordsPerMinute: 80,
      typingDelayMs: 4,
      postActionDelayMs: 75,
      maxChars: 4000,
      templateOverride: ""
  };

  const elements = {
    openaiApiKey: document.getElementById("openai-api-key"),
    openaiModel: document.getElementById("openai-model"),
    wordsPerMinute: document.getElementById("words-per-minute"),
    typingDelayMs: document.getElementById("typing-delay-ms"),
    postActionDelayMs: document.getElementById("post-action-delay-ms"),
    maxChars: document.getElementById("max-chars"),
    templateOverride: document.getElementById("template-override"),
    runBanner: document.getElementById("run-banner"),
    runBannerText: document.getElementById("run-banner-text"),
    statusLog: document.getElementById("status-log"),
    resultJson: document.getElementById("result-json"),
    saveAllSettings: document.getElementById("save-all-settings"),
    runWorkflow: document.getElementById("run-workflow"),
    stopWorkflow: document.getElementById("stop-workflow"),
    hoverStepSize: document.getElementById("hover-step-size"),
    hoverMaxPoints: document.getElementById("hover-max-points"),
    hoverHoverSettleMs: document.getElementById("hover-hover-settle-ms"),
    hoverMovementSteps: document.getElementById("hover-movement-steps"),
    hoverMovementStepDelayMs: document.getElementById("hover-movement-step-delay-ms"),
    hoverMovementJitterPx: document.getElementById("hover-movement-jitter-px"),
    hoverCursorMaskRadiusPx: document.getElementById("hover-cursor-mask-radius-px"),
    hoverPixelDiffThreshold: document.getElementById("hover-pixel-diff-threshold"),
    hoverMinChangedPixels: document.getElementById("hover-min-changed-pixels"),
    hoverEdgeMarginPx: document.getElementById("hover-edge-margin-px")
  };

  function log(message, isError) {
    const line = `[${new Date().toISOString()}] ${message}`;
    elements.statusLog.textContent += `${line}\n`;
    elements.statusLog.scrollTop = elements.statusLog.scrollHeight;
    elements.statusLog.classList.toggle("status-error", Boolean(isError));
  }

  function setResult(payload) {
    elements.resultJson.textContent = JSON.stringify(payload, null, 2);
  }

  function setScreenScribeControlsDisabled(disabled) {
    elements.saveAllSettings.disabled = disabled;
    elements.stopWorkflow.disabled = disabled;
    if (disabled) {
      elements.runWorkflow.disabled = true;
    } else {
      syncTemplateState();
    }
  }

  function setRunBanner(visible, message) {
    elements.runBanner.hidden = !visible;
    if (message) {
      elements.runBannerText.textContent = message;
    }
  }

  function syncTemplateState() {
    elements.runWorkflow.disabled = !elements.templateOverride.value.trim();
  }

  function clamp(value, min, max) {
    return Math.min(max, Math.max(min, value));
  }

  function applySettings(settings) {
    const merged = Object.assign({}, DEFAULTS, settings || {});
    elements.openaiApiKey.value = merged.openaiApiKey || "";
    elements.openaiModel.value = merged.openaiModel;
    elements.wordsPerMinute.value = String(merged.wordsPerMinute);
    elements.typingDelayMs.value = String(merged.typingDelayMs);
    elements.postActionDelayMs.value = String(merged.postActionDelayMs);
    elements.maxChars.value = String(merged.maxChars);
    elements.templateOverride.value = merged.templateOverride || "";
  }

  function readSettings() {
    return {
      openaiApiKey: elements.openaiApiKey.value.trim(),
      openaiModel: elements.openaiModel.value.trim() || DEFAULTS.openaiModel,
      wordsPerMinute: Math.max(1, Number(elements.wordsPerMinute.value) || DEFAULTS.wordsPerMinute),
      typingDelayMs: Math.max(0, Number(elements.typingDelayMs.value) || DEFAULTS.typingDelayMs),
      postActionDelayMs: Math.max(0, Number(elements.postActionDelayMs.value) || DEFAULTS.postActionDelayMs),
      maxChars: Math.max(1, Number(elements.maxChars.value) || DEFAULTS.maxChars),
      templateOverride: elements.templateOverride.value
    };
  }

  function readHoverSettings() {
    return {
      step_size: Number(elements.hoverStepSize.value),
      max_points: Math.max(1, Number(elements.hoverMaxPoints.value) || 10),
      hover_settle_ms: Number(elements.hoverHoverSettleMs.value),
      movement_steps: Number(elements.hoverMovementSteps.value),
      movement_step_delay_ms: Number(elements.hoverMovementStepDelayMs.value),
      movement_jitter_px: Number(elements.hoverMovementJitterPx.value),
      cursor_mask_radius_px: Number(elements.hoverCursorMaskRadiusPx.value),
      pixel_diff_threshold: Number(elements.hoverPixelDiffThreshold.value),
      min_changed_pixels: Number(elements.hoverMinChangedPixels.value),
      edge_margin_px: Number(elements.hoverEdgeMarginPx.value)
    };
  }

  function applyHoverSettings(settings) {
    if (!settings) {
      return;
    }
    if (settings.step_size !== undefined) elements.hoverStepSize.value = String(settings.step_size);
    if (settings.max_points !== undefined) elements.hoverMaxPoints.value = String(Math.max(1, Number(settings.max_points) || 10));
    if (settings.hover_settle_ms !== undefined) elements.hoverHoverSettleMs.value = String(settings.hover_settle_ms);
    if (settings.movement_steps !== undefined) elements.hoverMovementSteps.value = String(settings.movement_steps);
    if (settings.movement_step_delay_ms !== undefined) elements.hoverMovementStepDelayMs.value = String(settings.movement_step_delay_ms);
    if (settings.movement_jitter_px !== undefined) elements.hoverMovementJitterPx.value = String(settings.movement_jitter_px);
    if (settings.cursor_mask_radius_px !== undefined) elements.hoverCursorMaskRadiusPx.value = String(settings.cursor_mask_radius_px);
    if (settings.pixel_diff_threshold !== undefined) elements.hoverPixelDiffThreshold.value = String(settings.pixel_diff_threshold);
    if (settings.min_changed_pixels !== undefined) elements.hoverMinChangedPixels.value = String(settings.min_changed_pixels);
    if (settings.edge_margin_px !== undefined) elements.hoverEdgeMarginPx.value = String(settings.edge_margin_px);
  }

  async function saveSettings() {
    const response = await fetch(SETTINGS_API_PATH, {
      method: "PUT",
      credentials: "same-origin",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(readSettings(), null, 2)
    });
    if (!response.ok) {
      const text = await response.text().catch(() => "");
      throw new Error(`Failed to save settings on the KVM: ${response.status} ${text}`.trim());
    }
  }

  async function hoverApiRequest(path, options) {
    const response = await fetch(`${HOVER_API_ROOT}${path}`, Object.assign({ credentials: "same-origin" }, options || {}));
    if (!response.ok) {
      const text = await response.text().catch(() => "");
      throw new Error(`${response.status} ${text}`.trim());
    }
    return response.json();
  }

  async function screenScribeApiRequest(path, options) {
    const response = await fetch(`${SCREEN_SCRIBE_API_ROOT}${path}`, Object.assign({ credentials: "same-origin" }, options || {}));
    if (!response.ok) {
      const text = await response.text().catch(() => "");
      throw new Error(`${response.status} ${text}`.trim());
    }
    return response.json();
  }

  async function loadHoverSettings() {
    const payload = await hoverApiRequest("/settings");
    applyHoverSettings(payload.result);
    setResult(payload);
  }

  async function saveHoverSettings() {
    const payload = await hoverApiRequest("/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(readHoverSettings())
    });
    setResult(payload);
  }

  async function saveAllSettings() {
    await Promise.all([saveSettings(), saveHoverSettings()]);
    log("Saved Screen Scribe and Hover Scanner settings.");
  }

  async function refreshHoverStatus(options) {
    const payload = await hoverApiRequest("/status");
    const result = payload.result || {};
    const phase = result.current_status && result.current_status.phase ? result.current_status.phase : "unknown";
    const scanning = Boolean(result.scanning);
    if (phase !== "idle" || scanning || phase === "error") {
      if (phase !== lastHoverLoggedPhase || scanning !== lastHoverLoggedScanning) {
        log(`Hover Scanner status: phase=${phase}, scanner_running=${scanning}`);
      }
    }
    lastHoverLoggedPhase = phase;
    lastHoverLoggedScanning = scanning;
    setResult(payload);
    return payload;
  }

  async function startHoverScan() {
    const hoverSettings = readHoverSettings();
    await saveHoverSettings();
    const payload = await hoverApiRequest("/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ coverage_ratio: HOVER_SCAN_COVERAGE_RATIO, max_points: hoverSettings.max_points })
    });
    log(`Hover scan started for ${(HOVER_SCAN_COVERAGE_RATIO * 100).toFixed(0)}% coverage.`);
    setResult(payload);
  }

  async function stopHoverScan() {
    const payload = await hoverApiRequest("/stop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    });
    log("Hover scan stop requested.");
    setResult(payload);
  }

  function startHoverPolling() {
    if (hoverPollTimer !== null) {
      window.clearInterval(hoverPollTimer);
    }
    hoverPollTimer = window.setInterval(function () {
      refreshHoverStatus({ silentIdle: true }).catch(function (error) {
        log(`Hover Scanner status poll failed: ${String(error)}`, true);
      });
    }, 2000);
  }

  async function refreshScreenScribeStatus() {
    const payload = await screenScribeApiRequest("/status");
    const result = payload.result || {};
    const phase = result.current_status && result.current_status.phase ? result.current_status.phase : "unknown";
    const running = Boolean(result.running);
    if (phase !== lastScreenScribeLoggedPhase) {
      if (phase !== "idle" || running) {
        log(`Screen Scribe status: phase=${phase}, running=${running}`);
      }
      lastScreenScribeLoggedPhase = phase;
    }
    elements.runWorkflow.disabled = running || !elements.templateOverride.value.trim();
    elements.stopWorkflow.disabled = !running;
    setResult(payload);
    if (running) {
      setRunBanner(true, `Automation is running: ${phase}.`);
    } else {
      setRunBanner(false);
    }
    return payload;
  }

  function startScreenScribePolling() {
    if (screenScribePollTimer !== null) {
      window.clearInterval(screenScribePollTimer);
    }
    screenScribePollTimer = window.setInterval(function () {
      refreshScreenScribeStatus().catch(function (error) {
        log(`Screen Scribe status poll failed: ${String(error)}`, true);
      });
    }, 2000);
  }

  function createRunToken() {
    return `${Date.now()}-${Math.random().toString(16).slice(2)}`;
  }

  function readRunLock() {
    try {
      const raw = localStorage.getItem(RUN_LOCK_KEY);
      if (!raw) {
        return null;
      }
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== "object") {
        localStorage.removeItem(RUN_LOCK_KEY);
        return null;
      }
      if (typeof parsed.createdAt !== "number" || (Date.now() - parsed.createdAt) > LOCK_TTL_MS) {
        localStorage.removeItem(RUN_LOCK_KEY);
        return null;
      }
      return parsed;
    } catch (error) {
      localStorage.removeItem(RUN_LOCK_KEY);
      return null;
    }
  }

  function acquireRunLock() {
    const existing = readRunLock();
    if (existing) {
      throw new Error("Screen Scribe is already running in another page or tab. Wait for it to finish before starting a new run.");
    }
    const token = createRunToken();
    const lock = { token, createdAt: Date.now() };
    localStorage.setItem(RUN_LOCK_KEY, JSON.stringify(lock));
    const confirmed = readRunLock();
    if (!confirmed || confirmed.token !== token) {
      throw new Error("Failed to acquire the Screen Scribe run lock.");
    }
    return token;
  }

  function refreshRunLock(token) {
    const current = readRunLock();
    if (!current || current.token !== token) {
      throw new Error("Screen Scribe run lock was lost.");
    }
    localStorage.setItem(RUN_LOCK_KEY, JSON.stringify({ token, createdAt: Date.now() }));
  }

  function releaseRunLock(token) {
    const current = readRunLock();
    if (current && current.token === token) {
      localStorage.removeItem(RUN_LOCK_KEY);
    }
    localStorage.removeItem(STOP_KEY);
  }

  function clearStopRequest() {
    localStorage.removeItem(STOP_KEY);
  }

  function requestStop() {
    localStorage.setItem(STOP_KEY, JSON.stringify({ requestedAt: Date.now() }));
  }

  function isStopRequested() {
    return Boolean(localStorage.getItem(STOP_KEY));
  }

  function ensureNotStopped() {
    if (isStopRequested()) {
      throw new Error("Screen Scribe was stopped by the user.");
    }
  }

  async function loadSettings() {
    try {
      const response = await fetch(SETTINGS_API_PATH, {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store"
      });
      if (response.status === 404) {
        applySettings(DEFAULTS);
        log("Loaded default settings.");
        return;
      }
      if (!response.ok) {
        const text = await response.text().catch(() => "");
        throw new Error(`Failed to load settings from the KVM: ${response.status} ${text}`.trim());
      }
      const payload = await response.json();
      applySettings(payload || DEFAULTS);
    } catch (error) {
      applySettings(DEFAULTS);
      log(`Failed to load settings from the KVM: ${String(error)}`, true);
    }
  }

  async function sleep(ms) {
    await new Promise((resolve) => window.setTimeout(resolve, ms));
  }

  async function delayBeforeExecution(token) {
    for (let remaining = EXECUTION_LEAD_TIME_MS / 1000; remaining > 0; remaining -= 1) {
      ensureNotStopped();
      refreshRunLock(token);
      setRunBanner(true, `Execution starts in ${remaining}s.`);
      log(`Execution starts in ${remaining}s.`);
      await sleep(1000);
    }
  }

  async function delayBeforeCapture() {
    setScreenScribeControlsDisabled(true);
    setRunBanner(true, "Template capture is waiting 5s for you to position the target screen.");
    try {
      for (let remaining = EXECUTION_LEAD_TIME_MS / 1000; remaining > 0; remaining -= 1) {
        ensureNotStopped();
        setRunBanner(true, `Template capture starts in ${remaining}s. Switch to the target screen now.`);
        log(`Template capture starts in ${remaining}s. Switch to the target screen now.`);
        await sleep(1000);
      }
    } finally {
      setScreenScribeControlsDisabled(false);
      setRunBanner(false);
    }
  }

  async function kvmdRequest(path, options) {
    const response = await fetch(path, Object.assign({ credentials: "same-origin" }, options || {}));
    if (!response.ok) {
      const text = await response.text().catch(() => "");
      throw new Error(`KVMD request failed: ${response.status} ${response.statusText} ${text}`.trim());
    }
    const contentType = response.headers.get("content-type") || "";
    if (contentType.includes("application/json")) {
      return response.json();
    }
    return response;
  }

  async function blobToDataUrl(blob) {
    await 0;
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = () => reject(new Error("Failed to read snapshot blob"));
      reader.readAsDataURL(blob);
    });
  }

  async function getSnapshot() {
    const response = await kvmdRequest("/api/streamer/snapshot");
    const blob = await response.blob();
    return {
      blob,
      dataUrl: await blobToDataUrl(blob),
      mimeType: blob.type || "image/jpeg"
    };
  }

  function buildPrompt(snapshot, preferredMode) {
    return [
      "You are analyzing a single visible editor snapshot for a safe, deterministic coding-assistance workflow.",
      "",
      "Rules:",
      "- Analyze only what is visible on screen.",
      "- Do not assume hidden tabs, files, prompts, project state, or hidden context.",
      "- Identify the likely programming language.",
      "- Infer visible coding style and likely logic from the visible area only.",
      "- Generate a new code template in the same language and similar visible style/logic.",
      "- Recommend an insertion strategy from: new_file_then_type, move_to_blank_area_then_type, replace_selection, append_here.",
      "- Return strict JSON only.",
      "",
      "Requested JSON fields:",
      "- detected_language",
      "- confidence",
      "- inferred_file_type",
      "- coding_style_notes",
      "- visible_context_summary",
      "- suggested_filename",
      "- generation_rationale",
      "- generated_template",
      "- insertion_strategy",
      "- optional_follow_up_actions",
      "- warnings",
      "",
      "Snapshot facts:",
      `- mime_type: ${snapshot.mimeType}`,
      "- preferred_mode: append_here"
    ].join("\n");
  }

  async function testKvmdSession() {
    const [info, hid] = await Promise.all([kvmdRequest("/api/info"), kvmdRequest("/api/hid")]);
    return { info, hid };
  }

  async function testOpenAiApi(settings) {
    if (!settings.openaiApiKey) {
      throw new Error("OpenAI API key is required.");
    }
    const response = await fetch("https://api.openai.com/v1/chat/completions", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${settings.openaiApiKey}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        model: settings.openaiModel,
        messages: [{ role: "user", content: "Reply with the JSON object {\"ok\":true}." }],
        response_format: { type: "json_object" },
        max_completion_tokens: 16
      })
    });
    if (!response.ok) {
      const text = await response.text().catch(() => "");
      throw new Error(`OpenAI preflight failed: ${response.status} ${text}`.trim());
    }
    return response.json();
  }

  function getMessageContent(payload) {
    const message = payload && payload.choices && payload.choices[0] && payload.choices[0].message;
    if (!message) {
      throw new Error("OpenAI response did not include choices[0].message.");
    }
    if (typeof message.content === "string") {
      return message.content;
    }
    if (Array.isArray(message.content)) {
      return message.content.map((item) => item.text || "").join("");
    }
    throw new Error("OpenAI message content format was not recognized.");
  }

  function parseJsonPayload(raw) {
    if (typeof raw !== "string") {
      return raw;
    }
    const trimmed = raw.trim();
    try {
      return JSON.parse(trimmed);
    } catch (error) {
      const unfenced = trimmed.replace(/^```json\s*/i, "").replace(/^```\s*/i, "").replace(/\s*```$/, "");
      try {
        return JSON.parse(unfenced);
      } catch (nestedError) {
        const firstBrace = unfenced.indexOf("{");
        const lastBrace = unfenced.lastIndexOf("}");
        if (firstBrace >= 0 && lastBrace > firstBrace) {
          return JSON.parse(unfenced.slice(firstBrace, lastBrace + 1));
        }
        throw nestedError;
      }
    }
  }

  function parseTaggedLines(raw) {
    const lines = String(raw || "").split(/\r?\n/);
    const result = {};
    for (const line of lines) {
      const match = line.match(/^\s*([A-Z_]+)\s*:\s*(.*)\s*$/);
      if (!match) {
        continue;
      }
      result[match[1]] = match[2];
    }
    return result;
  }

  function salvageVerificationPayload(raw) {
    const text = String(raw || "");
    const tagged = parseTaggedLines(text);
    if (Object.keys(tagged).length) {
      return {
        ok: /^true$/i.test(tagged.OK || ""),
        visible_excerpt: (tagged.VISIBLE_EXCERPT || "").replace(/\\n/g, "\n"),
        reason: tagged.REASON || "No reason returned."
      };
    }
    const okMatch = text.match(/["'\s{,]ok["'\s}]*:\s*(true|false)/i);
    const reasonMatch = text.match(/["'\s{,]reason["'\s}]*:\s*["']?([\s\S]*?)(?:["']\s*(?:,|\}|$)|$)/i);
    const excerptMatch = text.match(/["'\s{,]visible_excerpt["'\s}]*:\s*["']?([\s\S]*?)(?:["']\s*(?:,|\}|$)|$)/i);
    return {
      ok: okMatch ? /^true$/i.test(okMatch[1]) : false,
      visible_excerpt: excerptMatch ? excerptMatch[1].replace(/\\n/g, "\n").trim() : "",
      reason: reasonMatch ? reasonMatch[1].replace(/\\n/g, "\n").trim() : "Failed to parse verification response."
    };
  }

  function normalizeAnalysis(analysis) {
    if (!analysis || typeof analysis !== "object") {
      throw new Error("Analysis payload was empty.");
    }
    if (!analysis.insertion_strategy || typeof analysis.insertion_strategy !== "object") {
      analysis.insertion_strategy = {
        mode: "new_file_then_type",
        preferred_actions: ["open_new_file", "type_template"]
      };
    }
    if (!Array.isArray(analysis.coding_style_notes)) {
      analysis.coding_style_notes = [];
    }
    if (!Array.isArray(analysis.optional_follow_up_actions)) {
      analysis.optional_follow_up_actions = [];
    }
    if (!Array.isArray(analysis.warnings)) {
      analysis.warnings = [];
    }
    analysis.confidence = Number(analysis.confidence || 0);
    analysis.generated_template = analysis.generated_template || "";
  }

  async function analyzeSnapshot(snapshot, settings) {
    const response = await fetch("https://api.openai.com/v1/chat/completions", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${settings.openaiApiKey}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        model: settings.openaiModel,
        response_format: { type: "json_object" },
        max_completion_tokens: 1600,
        messages: [{
          role: "user",
          content: [
            { type: "text", text: buildPrompt(snapshot, "append_here") },
            { type: "image_url", image_url: { url: snapshot.dataUrl } }
          ]
        }]
      })
    });
    if (!response.ok) {
      const text = await response.text().catch(() => "");
      throw new Error(`OpenAI analysis failed: ${response.status} ${text}`.trim());
    }
    const payload = await response.json();
    const analysis = parseJsonPayload(getMessageContent(payload));
    normalizeAnalysis(analysis);
    return analysis;
  }

  async function openAiVisionVerification(settings, prompt, snapshot, maxCompletionTokens) {
    const response = await fetch("https://api.openai.com/v1/chat/completions", {
      method: "POST",
      headers: {
        Authorization: `Bearer ${settings.openaiApiKey}`,
        "Content-Type": "application/json"
      },
      body: JSON.stringify({
        model: settings.openaiModel,
        max_completion_tokens: maxCompletionTokens || 500,
        messages: [{
          role: "user",
          content: [
            { type: "text", text: prompt },
            { type: "image_url", image_url: { url: snapshot.dataUrl } }
          ]
        }]
      })
    });
    if (!response.ok) {
      const text = await response.text().catch(() => "");
      throw new Error(`OpenAI verification failed: ${response.status} ${text}`.trim());
    }
    const raw = getMessageContent(await response.json());
    try {
      return parseJsonPayload(raw);
    } catch (error) {
      return salvageVerificationPayload(raw);
    }
  }

  function buildVerificationPrompt(stage, details) {
    const base = [
      "You are verifying a KVM editor automation workflow from a single screenshot.",
      "Only use what is visibly present in the screenshot.",
      "OCR the visible editor region if possible.",
      "Return exactly these three lines and nothing else:",
      "OK: true|false",
      "VISIBLE_EXCERPT: single line text, use \\n escapes for line breaks",
      "REASON: short explanation"
    ];
    if (stage === "preflight") {
      base.push("Confirm a code editor or text editor is visible and ready for automation.");
    } else if (stage === "blank_editor") {
      base.push("Confirm a new file or blank editor is visible and ready to receive typed content.");
    } else if (stage === "line_context") {
      base.push("Confirm editor context is still valid before typing the next line.");
      base.push("A completely blank editor is valid here if the editor remains focused and ready for typing.");
      base.push("Return OK: true for a blank new file with a visible caret or otherwise clearly ready editor.");
      base.push("Do not require previously typed lines to remain visible on screen.");
      base.push("If the editor is focused, no blocking dialog is visible, and typing can continue, return OK: true.");
      base.push(`Next line index: ${details.lineIndex}.`);
    } else if (stage === "line_present") {
      base.push("OCR the exact visible line that should match the expected line.");
      base.push("Put the OCR text into VISIBLE_EXCERPT exactly as seen, without explanation or corrections.");
      base.push("If the line is not clearly visible, set OK: false and explain why in REASON.");
      base.push(`Expected line: ${JSON.stringify(details.expectedLine)}.`);
    } else if (stage === "full_visible_result") {
      base.push("Confirm the visible editor content matches the current typed result as seen on screen.");
      base.push(`Visible result excerpt to expect: ${JSON.stringify(details.expectedExcerpt)}.`);
    } else if (stage === "save_outcome") {
      base.push("Confirm the save action completed without a blocking dialog and the editor still looks usable.");
      if (details.filename) {
        base.push(`Expected filename if visible: ${JSON.stringify(details.filename)}.`);
      }
    }
    return base.join("\n");
  }

  function normalizeVerificationResult(payload, details) {
    const visibleExcerpt = payload && payload.visible_excerpt ? String(payload.visible_excerpt) : "";
    const reason = payload && payload.reason ? String(payload.reason) : "No reason returned.";
    let ok = Boolean(payload && payload.ok);
    const stage = details && details.stage ? String(details.stage) : "";
    const expectedLine = details && details.expectedLine ? String(details.expectedLine) : "";
    const evidenceText = `${visibleExcerpt}\n${reason}`.toLowerCase();
    if (!ok && expectedLine) {
      const normalizedExpectedLine = expectedLine.toLowerCase();
      if (
        evidenceText.includes(normalizedExpectedLine) &&
        (
          /exact expected line/.test(evidenceText) ||
          /contains the exact expected line/.test(evidenceText) ||
          /line appears/.test(evidenceText) ||
          /visible editor text contains/.test(evidenceText)
        )
      ) {
        ok = true;
      }
    }
    if (!ok && stage === "blank_editor") {
      if (
        /blank editor/.test(evidenceText) ||
        /completely empty/.test(evidenceText) ||
        /ready to receive typed content/.test(evidenceText) ||
        /new or blank file/.test(evidenceText) ||
        /ready for typing/.test(evidenceText)
      ) {
        ok = true;
      }
    }
    if (!ok && stage === "preflight") {
      if (
        /editor window is visible/.test(evidenceText) ||
        /ready for automation/.test(evidenceText) ||
        /text editor/.test(evidenceText) ||
        /code editor/.test(evidenceText)
      ) {
        ok = true;
      }
    }
    if (!ok && stage === "line_context") {
      if (
        (
          /focused/.test(evidenceText) ||
          /caret/.test(evidenceText) ||
          /editor shows code/.test(evidenceText) ||
          /editor is open/.test(evidenceText)
        ) &&
        (
          /ready for typing/.test(evidenceText) ||
          /ready for the next line/.test(evidenceText) ||
          /completely blank/.test(evidenceText) ||
          /typing can continue/.test(evidenceText) ||
          /no blocking dialog/.test(evidenceText)
        )
      ) {
        ok = true;
      }
    }
    if (!ok && stage === "save_outcome") {
      if (
        /save action completed/.test(evidenceText) ||
        /editor still looks usable/.test(evidenceText) ||
        /saved successfully/.test(evidenceText)
      ) {
        ok = true;
      }
    }
    return {
      ok,
      visibleExcerpt,
      reason
    };
  }

  function normalizeComparableLine(text) {
    return String(text || "").replace(/\s+$/g, "");
  }

  function normalizeComparableLineNoIndent(text) {
    return normalizeComparableLine(text).replace(/^\s+/, "");
  }

  function levenshteinDistance(left, right) {
    const a = normalizeComparableLine(left);
    const b = normalizeComparableLine(right);
    const rows = a.length + 1;
    const cols = b.length + 1;
    const matrix = Array.from({ length: rows }, () => new Array(cols).fill(0));
    for (let i = 0; i < rows; i += 1) matrix[i][0] = i;
    for (let j = 0; j < cols; j += 1) matrix[0][j] = j;
    for (let i = 1; i < rows; i += 1) {
      for (let j = 1; j < cols; j += 1) {
        const cost = a[i - 1] === b[j - 1] ? 0 : 1;
        matrix[i][j] = Math.min(
          matrix[i - 1][j] + 1,
          matrix[i][j - 1] + 1,
          matrix[i - 1][j - 1] + cost
        );
      }
    }
    return matrix[a.length][b.length];
  }

  function lineLooksVerified(expectedLine, verification) {
    const expected = normalizeComparableLine(expectedLine);
    const observed = normalizeComparableLine(verification.visibleExcerpt);
    const expectedNoIndent = normalizeComparableLineNoIndent(expectedLine);
    const observedNoIndent = normalizeComparableLineNoIndent(verification.visibleExcerpt);
    if (!expected) {
      return verification.ok;
    }
    if (observed === expected) {
      return true;
    }
    if (observedNoIndent === expectedNoIndent) {
      return true;
    }
    if (!observed) {
      return verification.ok;
    }
    const distance = Math.min(
      levenshteinDistance(expected, observed),
      levenshteinDistance(expectedNoIndent, observedNoIndent)
    );
    return distance <= 1;
  }

  async function verifySnapshotStage(stage, settings, details, existingSnapshot) {
    const snapshot = existingSnapshot || await getSnapshot();
    const payload = await openAiVisionVerification(settings, buildVerificationPrompt(stage, details || {}), snapshot, 350);
    return {
      snapshot: { mimeType: snapshot.mimeType, bytes: snapshot.blob.size },
      verification: normalizeVerificationResult(payload, Object.assign({ stage }, details || {}))
    };
  }

  async function waitForScreenSettle(stage, attempt) {
    const multiplier = Math.max(1, attempt || 1);
    const delayMs = SCREEN_SETTLE_DELAY_MS * multiplier;
    log(`Waiting ${delayMs}ms for screen settle before ${stage} capture.`);
    await sleep(delayMs);
  }

  async function generateTemplateFromCurrentScreen() {
    const settings = readSettings();
    if (!settings.openaiApiKey) {
      throw new Error("OpenAI API key is required to generate a template.");
    }
    clearStopRequest();
    await delayBeforeCapture();
    const kvmdSession = await testKvmdSession();
    const snapshot = await getSnapshot();
    const analysis = await analyzeSnapshot(snapshot, settings);
    elements.templateOverride.value = analysis.generated_template || "";
    syncTemplateState();
    return {
      kvmdSession,
      snapshot: { mimeType: snapshot.mimeType, bytes: snapshot.blob.size },
      analysis
    };
  }

  function normalizeInsertionMode(mode, preferredMode) {
    const normalized = String(mode || "").toLowerCase().replace(/[\s-]+/g, "_");
    if (normalized.includes("blank_area")) return "move_to_blank_area_then_type";
    if (normalized.includes("replace")) return "replace_selection";
    if (normalized.includes("append")) return "append_here";
    if (normalized.includes("new_file")) return "new_file_then_type";
    if (preferredMode === "blank-area") return "move_to_blank_area_then_type";
    if (preferredMode === "replace-selection") return "replace_selection";
    if (preferredMode === "append") return "append_here";
    return "new_file_then_type";
  }

  function buildPlan(analysis, settings, templateText) {
    const text = (templateText || analysis.generated_template || "").slice(0, settings.maxChars);
    if (!text) {
      return { dryRun: false, actions: [{ action: "no_op", parameters: { reason: "empty_template" } }], warnings: ["Template text was empty."] };
    }
    return {
      dryRun: false,
      actions: [{ action: "type_template", parameters: { text } }],
      warnings: analysis.warnings || []
    };
  }

  async function sendShortcut(keys) {
    ensureNotStopped();
    const params = new URLSearchParams({ keys: keys.join(",") });
    await kvmdRequest(`/api/hid/events/send_shortcut?${params.toString()}`, { method: "POST" });
  }

  async function sendKey(key, state, finish) {
    ensureNotStopped();
    const params = new URLSearchParams({ key });
    if (state !== undefined && state !== null) params.set("state", String(Boolean(state)));
    if (finish) params.set("finish", "true");
    await kvmdRequest(`/api/hid/events/send_key?${params.toString()}`, { method: "POST" });
  }

  async function sendMouseRelative(deltaX, deltaY) {
    ensureNotStopped();
    const params = new URLSearchParams({ delta_x: String(deltaX), delta_y: String(deltaY) });
    await kvmdRequest(`/api/hid/events/send_mouse_relative?${params.toString()}`, { method: "POST" });
  }

  async function printChunk(text, settings) {
    ensureNotStopped();
    await kvmdRequest("/api/hid/print", {
      method: "POST",
      headers: { "Content-Type": "text/plain;charset=utf-8" },
      body: text
    });
  }

  function printDelaySeconds(settings) {
    const charsPerWord = 5;
    const baseSeconds = 60 / (Math.max(1, settings.wordsPerMinute) * charsPerWord);
    const extraSeconds = Math.max(0, settings.typingDelayMs) / 1000;
    return baseSeconds + extraSeconds;
  }

  async function typeLine(line, settings, lineIndex) {
    const text = String(line || "");
    if (!text.length) {
      log(`Typing blank line ${lineIndex + 1}.`);
      return;
    }
    const delayMs = Math.round(printDelaySeconds(settings) * 1000);
    log(`Typing line ${lineIndex + 1}: ${JSON.stringify(text)}`);
    for (let index = 0; index < text.length; index += 1) {
      ensureNotStopped();
      await printChunk(text[index], settings);
      await sleep(delayMs);
    }
  }

  async function typeNewline(settings, lineIndex) {
    log(`Typing newline after line ${lineIndex + 1}.`);
    await printChunk("\n", settings);
    await sleep(Math.round(printDelaySeconds(settings) * 1000));
    await sleep(settings.postActionDelayMs);
  }

  async function typeText(text, settings) {
    const lines = String(text || "").replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n");
    for (let lineIndex = 0; lineIndex < lines.length; lineIndex += 1) {
      await typeLine(lines[lineIndex], settings, lineIndex);
      if (lineIndex < lines.length - 1) {
        await typeNewline(settings, lineIndex);
      }
    }
  }

  async function sendKeySequence(keys, settings) {
    for (const key of keys) {
      ensureNotStopped();
      await sendKey(key, true, false);
      await sleep(settings.postActionDelayMs);
      await sendKey(key, false, false);
      await sleep(settings.postActionDelayMs);
    }
  }

  async function executePlan(plan, settings) {
    for (let index = 0; index < plan.actions.length; index += 1) {
      ensureNotStopped();
      const step = plan.actions[index];
      log(`Executing action ${index + 1}/${plan.actions.length}: ${step.action}`);
      if (step.action === "type_template" || step.action === "replace_selection") {
        await typeText(step.parameters.text, settings);
      } else if (step.action === "no_op") {
        log(`No-op reason: ${step.parameters.reason || "unknown"}`);
      } else {
        throw new Error(`Unsupported action: ${step.action}`);
      }
      if ((index + 1) % 3 === 0) {
        await sendMouseRelative(1, 0);
        await sendMouseRelative(-1, 0);
      }
      await sleep(settings.postActionDelayMs);
    }
  }

  async function saveCurrentFile(settings) {
    log("Saving with Ctrl+S.");
    await sendShortcut(["ControlLeft", "KeyS"]);
    await sleep(settings.postActionDelayMs);
  }

  async function clearEditorForNextCycle(settings) {
    log("Clearing editor with Ctrl+A and Delete.");
    await sendShortcut(["ControlLeft", "KeyA"]);
    await sleep(settings.postActionDelayMs);
    await sendKeySequence(["Delete"], settings);
    await sleep(settings.postActionDelayMs);
    await saveCurrentFile(settings);
  }

  async function waitForHoverScanCompletion() {
    while (true) {
      ensureNotStopped();
      const payload = await refreshHoverStatus({ silentIdle: true });
      const result = payload.result || {};
      const phase = result.current_status && result.current_status.phase ? result.current_status.phase : "unknown";
      if (!result.scanning && (phase === "idle" || phase === "error")) {
        return payload;
      }
      await sleep(2000);
    }
  }

  function buildVisibleExcerpt(lines) {
    const subset = lines.length <= 6 ? lines : lines.slice(Math.max(0, lines.length - 6));
    return subset.join("\n");
  }

  async function verifyOrAbort(stage, settings, details, existingSnapshot) {
    const result = await verifySnapshotStage(stage, settings, details, existingSnapshot);
    log(`Verification ${stage}: ${result.verification.ok ? "ok" : "failed"} - ${result.verification.reason}`);
    if (!result.verification.ok) {
      throw new Error(`Verification failed at ${stage}: ${result.verification.reason}`);
    }
    return result;
  }

  async function verifyLineWithRetry(line, settings) {
    if (!String(line || "").trim()) {
      return verifyOrAbort("line_context", settings, { lineIndex: "blank-line" });
    }
    let lastResult = null;
    for (let attempt = 1; attempt <= MAX_LINE_VERIFY_ATTEMPTS; attempt += 1) {
      await waitForScreenSettle("line verification", attempt);
      const result = await verifySnapshotStage("line_present", settings, { expectedLine: line });
      const verified = lineLooksVerified(line, result.verification);
      lastResult = result;
      if (attempt === 1) {
        log(`Line verification: ${verified ? "ok" : "retry needed"} - ${result.verification.reason}`);
      } else {
        log(`Line verification retry ${attempt - 1}: ${verified ? "ok" : "retry needed"} - ${result.verification.reason}`);
      }
      if (verified) {
        return result;
      }
      if (attempt < MAX_LINE_VERIFY_ATTEMPTS) {
        await sleep(LINE_VERIFY_RETRY_DELAY_MS);
      }
    }
    throw new Error(`Typed line could not be verified: ${lastResult ? lastResult.verification.reason : "unknown verification failure"}`);
  }

  async function runVerifiedTypingCycle(text, settings, saveFilename, token, cycleIndex) {
    const lines = String(text || "").replace(/\r\n/g, "\n").replace(/\r/g, "\n").split("\n");
    if (cycleIndex === 0) {
      const preflightSnapshot = await getSnapshot();
      await verifyOrAbort("preflight", settings, {}, preflightSnapshot);
      log("Opening a new file.");
      await sendShortcut(["ControlLeft", "KeyN"]);
    } else {
      log(`Preparing loop cycle ${cycleIndex + 1}: select all and clear editor.`);
      await sendShortcut(["ControlLeft", "KeyA"]);
      await sendKeySequence(["Delete"], settings);
    }

    await sleep(settings.postActionDelayMs);
    await waitForScreenSettle("blank editor verification", 1);
    await verifyOrAbort("blank_editor", settings, {});

    for (let lineIndex = 0; lineIndex < lines.length; lineIndex += 1) {
      ensureNotStopped();
      refreshRunLock(token);
      await verifyOrAbort("line_context", settings, { lineIndex: lineIndex + 1 });
      await typeLine(lines[lineIndex], settings, lineIndex);
      await typeNewline(settings, lineIndex);
      await verifyLineWithRetry(lines[lineIndex], settings);
    }

    await waitForScreenSettle("full visible result verification", 1);
    await verifyOrAbort("full_visible_result", settings, { expectedExcerpt: buildVisibleExcerpt(lines) });

    log("Saving with Ctrl+S.");
    await sendShortcut(["ControlLeft", "KeyS"]);
    if (saveFilename) {
      await sleep(settings.postActionDelayMs);
      await typeText(saveFilename, settings);
      await sendKeySequence(["Enter"], settings);
    }
    await sleep(settings.postActionDelayMs);
    await waitForScreenSettle("save verification", 1);
    await verifyOrAbort("save_outcome", settings, { filename: saveFilename });
  }

  async function clearEditorAndRetype(loopText, settings, token, saveFilename) {
    let cycle = 1;
    while (true) {
      ensureNotStopped();
      refreshRunLock(token);
      setRunBanner(true, `Loop typing cycle ${cycle} is running. Click Stop Script to end it.`);
      log(`Starting loop typing cycle ${cycle}.`);
      await runVerifiedTypingCycle(loopText, settings, saveFilename, token, cycle);
      cycle += 1;
    }
  }

  async function gatherWorkflowData() {
    const settings = readSettings();
    const templateOverride = settings.templateOverride.trim();
    if (!templateOverride) {
      throw new Error("Template Override is required. Browser-side screen capture/generation has been disabled.");
    }
    const analysis = {
      detected_language: "template_override",
      confidence: 1,
      inferred_file_type: "manual",
      coding_style_notes: [],
      visible_context_summary: "Template override supplied from the admin page.",
      suggested_filename: "",
      generation_rationale: "Used the manually supplied template override.",
      generated_template: templateOverride,
      insertion_strategy: { mode: "append_here", preferred_actions: ["type_template"] },
      optional_follow_up_actions: [],
      warnings: []
    };
    const plan = buildPlan(analysis, settings, templateOverride);
    return {
      settings,
      kvmdSession: null,
      snapshot: null,
      analysis,
      plan
    };
  }

  async function runWorkflow() {
    if (workflowActionPending) {
      return;
    }
    workflowActionPending = true;
    await saveAllSettings();
    try {
      const payload = await screenScribeApiRequest("/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{}"
      });
      log("Automation started on the KVM backend.");
      setResult(payload);
      await refreshScreenScribeStatus();
    } finally {
      workflowActionPending = false;
    }
  }

  elements.runWorkflow.addEventListener("click", async function () {
    try {
      await runWorkflow();
    } catch (error) {
      setScreenScribeControlsDisabled(false);
      log(String(error), true);
      setResult({ error: String(error) });
    }
  });
  elements.saveAllSettings.addEventListener("click", function () {
    saveAllSettings().catch((error) => {
      log(String(error), true);
      setResult({ error: String(error) });
    });
  });
  elements.stopWorkflow.addEventListener("click", function () {
    if (workflowActionPending) {
      return;
    }
    workflowActionPending = true;
    screenScribeApiRequest("/stop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: "{}"
    }).then(function (payload) {
      log("Stop requested. Waiting for the backend worker to halt.");
      setResult(payload);
    }).catch(function (error) {
      log(String(error), true);
      setResult({ error: String(error) });
    }).finally(function () {
      workflowActionPending = false;
    });
  });
  elements.templateOverride.addEventListener("input", syncTemplateState);

  loadSettings();
  loadHoverSettings().catch((error) => {
    log(String(error), true);
    setResult({ error: String(error) });
  });
  syncTemplateState();
  elements.stopWorkflow.disabled = true;
  setRunBanner(false);
  refreshScreenScribeStatus().catch((error) => {
    log(String(error), true);
    setResult({ error: String(error) });
  });
  startScreenScribePolling();
  refreshHoverStatus({ silentIdle: true }).catch((error) => {
    log(String(error), true);
    setResult({ error: String(error) });
  });
  startHoverPolling();
  log("Console ready.");
})();
