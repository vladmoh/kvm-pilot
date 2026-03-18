(function () {
  "use strict";

  const BUTTON_ID = "screen-scribe-launcher";
  const STYLE_ID = "screen-scribe-launcher-style";

  function installStyle() {
    if (document.getElementById(STYLE_ID)) {
      return;
    }
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = [
      `#${BUTTON_ID}{`,
      "position:fixed",
      "right:20px",
      "bottom:60px",
      "z-index:2147483647",
      "display:flex",
      "align-items:center",
      "padding:12px 16px",
      "border-radius:999px",
      "border:1px solid rgba(16,74,56,0.55)",
      "background:#123d31",
      "color:#fff",
      "font:700 14px/1.2 'Segoe UI',sans-serif",
      "text-decoration:none",
      "box-shadow:0 16px 34px rgba(18,61,49,0.32)",
      "}",
      `#${BUTTON_ID}:hover{background:#1f5f4a}`
    ].join(";");
    document.head.appendChild(style);
  }

  function installButton() {
    if (document.getElementById(BUTTON_ID)) {
      return;
    }
    const anchor = document.createElement("a");
    anchor.id = BUTTON_ID;
    anchor.href = "/screen-scribe.html";
    anchor.textContent = "Screen Scribe";
    anchor.target = "_blank";
    anchor.rel = "noopener";
    document.body.appendChild(anchor);
  }

  function init() {
    installStyle();
    installButton();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
