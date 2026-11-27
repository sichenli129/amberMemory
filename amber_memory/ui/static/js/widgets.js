/* Shared pieces built from Tabler's components: modal dialogs, toasts, cards,
   badges, empty states. */
"use strict";

(function (A) {
  const h = A.h;

  // A Tabler modal. buttons: [{label, class, value}], resolves with the value
  // of the clicked button (null when closed). body: nodes.
  A.modal = function modal({ title, body, buttons, size, danger }) {
    return new Promise((resolve) => {
      const root = document.getElementById("modal-root");
      let done = false;
      const close = (value) => {
        if (done) return;
        done = true;
        document.removeEventListener("keydown", onKey);
        A.clear(root);
        resolve(value);
      };
      const onKey = (e) => { if (e.key === "Escape") close(null); };
      document.addEventListener("keydown", onKey);
      const footer = (buttons || [{ label: "Close", class: "btn", value: null }]).map((b) =>
        h("button", { type: "button", class: b.class || "btn", onclick: () => close(b.value) },
          b.icon ? A.icon(b.icon) : null, b.label));
      const dialog = h("div", { class: "modal modal-blur amber-open", role: "dialog",
                                "aria-modal": "true", onclick: (e) => { if (e.target === dialog) close(null); } },
        h("div", { class: "modal-dialog modal-dialog-centered " + (size || "") },
          h("div", { class: "modal-content" },
            h("button", { type: "button", class: "btn-close", "aria-label": "Close",
                          onclick: () => close(null) }),
            danger ? h("div", { class: "modal-status bg-danger" }) : null,
            h("div", { class: "modal-header" }, h("h5", { class: "modal-title" }, title)),
            h("div", { class: "modal-body" }, body),
            h("div", { class: "modal-footer" }, footer))));
      A.clear(root);
      root.appendChild(h("div", { class: "modal-backdrop amber-open" }));
      root.appendChild(dialog);
      const first = dialog.querySelector("input, textarea, select");
      if (first) first.focus();
    });
  };

  A.toast = function toast(message, kind) {
    const box = document.getElementById("toasts");
    const item = h("div", { class: "alert alert-" + (kind || "success") + " amber-toast",
                            role: "status" }, message);
    box.appendChild(item);
    setTimeout(() => item.remove(), kind === "danger" ? 9000 : 4000);
  };

  A.fail = function fail(err) {
    A.toast(err && err.message ? err.message : String(err), "danger");
  };

  A.badge = (text, color) => h("span", { class: "badge bg-" + (color || "secondary") + "-lt" }, text);

  A.card = (title, body, actions) =>
    h("div", { class: "card" },
      title ? h("div", { class: "card-header" }, h("h3", { class: "card-title" }, title),
                actions ? h("div", { class: "card-actions" }, actions) : null) : null,
      body);

  A.empty = (iconName, title, text) =>
    h("div", { class: "empty" },
      h("div", { class: "empty-icon" }, A.icon(iconName)),
      h("p", { class: "empty-title" }, title),
      text ? h("p", { class: "empty-subtitle text-secondary" }, text) : null);

  A.loading = () => h("div", { class: "amber-loading text-secondary" },
                      h("span", { class: "spinner-border spinner-border-sm me-2" }), "Loading…");

  A.errorBox = (err) => h("div", { class: "alert alert-danger" },
                          A.icon("alert-triangle", "alert-icon"),
                          err && err.message ? err.message : String(err));

  // A labelled block of stored text, shown as text (quoted when it is the owner's words).
  A.quote = (label, text) => h("div", { class: "amber-quote" },
    h("div", { class: "subheader mb-1" }, label),
    h("blockquote", { class: "amber-quote-text" }, text));

  A.notes = (notes) => (notes && notes.length)
    ? h("ul", { class: "amber-notes" }, notes.map((n) =>
        h("li", { class: n.startsWith("PERMANENT") || n.startsWith("WARNING") ? "text-danger" : "" }, n)))
    : null;
})(window.Amber);
