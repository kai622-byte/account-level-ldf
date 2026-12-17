// WebView2 runs this once, while only the bundled example is loaded.
// Until all three messages arrive, the host routes exports to temporary files.
(() => {
  const bridge = window.chrome.webview;
  try {
    if (document.documentElement.dataset.ready !== "1" || window.ldfSelfTest() !== "OK") {
      throw new Error("Calculation checks failed");
    }
    for (const id of ["saveCase", "export"]) {
      const button = document.getElementById(id);
      if (!button || button.disabled) throw new Error("Missing export");
      button.click();
    }
    bridge.postMessage("LDF-CHECK-OK");
  } catch {
    bridge.postMessage("LDF-CHECK-FAILED");
  }
})();
