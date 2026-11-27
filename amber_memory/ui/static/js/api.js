/* Talking to Python. The window's only door is pywebview.api.call(name, args)
   (amber_memory/ui/bridge.py), which runs one of Backend.ACTIONS. */
"use strict";

(function (A) {
  let ready = null;

  function whenReady() {
    if (!ready) {
      ready = new Promise((resolve) => {
        if (window.pywebview && window.pywebview.api && window.pywebview.api.call) {
          resolve();
        } else {
          window.addEventListener("pywebviewready", () => resolve(), { once: true });
        }
      });
    }
    return ready;
  }

  // Resolves with the action's data; rejects with an Error the owner can read.
  A.api = async function api(name, ...args) {
    await whenReady();
    const answer = await window.pywebview.api.call(name, args);
    if (!answer || answer.ok !== true) {
      const err = new Error((answer && answer.error) || "No answer from amber.");
      err.stale = !!(answer && answer.stale);
      throw err;
    }
    return answer.data;
  };
})(window.Amber);
