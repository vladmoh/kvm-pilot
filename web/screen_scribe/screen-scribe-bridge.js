(function () {
  "use strict";

  const BUTTON_ID = "screen-scribe-launcher";
  const STYLE_ID = "screen-scribe-launcher-style";
  let observer = null;

  function installStyle() {
    if (document.getElementById(STYLE_ID)) {
      return;
    }
    const style = document.createElement("style");
    style.id = STYLE_ID;
    style.textContent = [
      `#${BUTTON_ID}{`,
      "position:fixed !important",
      "top:16px !important",
      "right:16px !important",
      "z-index:2147483647 !important",
      "display:flex !important",
      "align-items:center !important",
      "justify-content:center !important",
      "min-width:168px !important",
      "padding:14px 18px !important",
      "border-radius:12px !important",
      "border:2px solid #7a1010 !important",
      "background:#b91c1c !important",
      "color:#ffffff !important",
      "font:700 14px/1.2 'Segoe UI',sans-serif !important",
      "text-decoration:none !important",
      "letter-spacing:0.02em !important",
      "box-shadow:0 12px 32px rgba(0,0,0,0.35) !important",
      "opacity:1 !important",
      "visibility:visible !important",
      "pointer-events:auto !important",
      "}",
      `#${BUTTON_ID}:hover{background:#991b1b !important}`,
      `#${BUTTON_ID}:focus{outline:3px solid rgba(255,255,255,0.6) !important; outline-offset:2px !important}`,
      `body #${BUTTON_ID}, html #${BUTTON_ID}{contain:layout style paint !important}`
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

  function ensureButton() {
    installStyle();
    installButton();
  }

  function startObserver() {
    if (observer) {
      return;
    }
    observer = new MutationObserver(function () {
      ensureButton();
    });
    observer.observe(document.documentElement, { childList: true, subtree: true });
    window.setInterval(ensureButton, 2000);
  }

  function init() {
    ensureButton();
    startObserver();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
