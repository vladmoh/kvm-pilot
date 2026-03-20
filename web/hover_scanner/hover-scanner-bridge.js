(function () {
  "use strict";
  if (document.getElementById("hover-scanner-launcher")) {
    return;
  }
  const button = document.createElement("button");
  button.id = "hover-scanner-launcher";
  button.type = "button";
  button.textContent = "Hover Scanner";
  Object.assign(button.style, {
    position: "fixed",
    right: "20px",
    bottom: "110px",
    zIndex: "9999",
    padding: "12px 16px",
    borderRadius: "999px",
    border: "none",
    background: "#0d5c63",
    color: "#fff",
    fontWeight: "700",
    cursor: "pointer",
    boxShadow: "0 12px 24px rgba(0,0,0,0.25)"
  });
  button.addEventListener("click", function () {
    window.location.href = "/screen-scribe.html#hover-scanner-section";
  });
  document.body.appendChild(button);
})();
