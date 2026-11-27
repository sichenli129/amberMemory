/* Settings: the switches the console's commands change, and backups. */
"use strict";

(function (A) {
  const h = A.h;

  async function set(name, value, reload) {
    try { await A.api("set_setting", name, value); A.toast("Saved."); } catch (e) { A.fail(e); }
    reload();
  }

  function item(title, help, control) {
    return h("div", { class: "list-group-item" },
      h("div", { class: "row align-items-center" },
        h("div", { class: "col" }, h("div", { class: "fw-medium" }, title),
          h("div", { class: "text-secondary small" }, help)),
        h("div", { class: "col-auto" }, control)));
  }

  function toggle(on, onChange) {
    const box = h("input", { class: "form-check-input", type: "checkbox", checked: on });
    box.addEventListener("change", () => onChange(box.checked));
    return h("label", { class: "form-check form-switch m-0" }, box);
  }

  function textSetting(value, placeholder, onSave) {
    const input = h("input", { class: "form-control", value, placeholder });
    return h("form", { class: "d-flex gap-2", onsubmit: (e) => { e.preventDefault(); onSave(input.value); } },
      input, h("button", { class: "btn", type: "submit" }, "Save"));
  }

  A.pages.settings = {
    title: "Settings", icon: "settings",
    async render(main, reload) {
      const [s, backups] = await Promise.all([A.api("get_settings"), A.api("list_backups")]);
      const recall = h("select", { class: "form-select" },
        ["off", "shadow", "on"].map((m) => h("option", { value: m }, m)));
      recall.value = s.auto_recall;
      recall.addEventListener("change", () => set("auto_recall", recall.value, reload));
      const folder = h("input", { class: "form-control", placeholder: "C:\\path\\to\\project" });
      const backupNow = async () => {
        try { const b = await A.api("backup_now"); A.toast("Backup written and verified: " + b.file); }
        catch (e) { A.fail(e); }
        reload();
      };
      return [
        A.card("Switches", h("div", { class: "list-group list-group-flush" },
          item("Main switch", s.kill_switch ? "Forced off by the AMBER_MEMORY environment variable."
            : "When off, no app reads or writes amber memory.", toggle(s.enabled, (v) => set("enabled", v, reload))),
          item("Auto-recall", "On every message, add relevant memories. Shadow: only log what it would add.",
            recall),
          item("After-session reviewer", "After each Claude Code session, its text (secrets masked, no tool " +
            "output) goes to " + s.reviewer_model + " for proposals, which wait in the inbox.",
            toggle(s.reviewer, (v) => set("reviewer", v, reload))),
          item("Reviewer and Librarian model", "claude-cli (your Claude Code sign-in), claude-cli:<model>, or a deepseek model.",
            textSetting(s.reviewer_model, "claude-cli", (v) => set("reviewer_model", v, reload))),
          item("Timezone", "auto, an offset like +08:00, or a name like Asia/Singapore. Now: " + s.owner_time,
            textSetting(s.timezone, "auto", (v) => set("timezone", v, reload))))),
        h("div", { class: "mt-3" }),
        A.card("Folders without auto-recall", h("div", { class: "card-body" },
          s.project_off.length
            ? h("div", { class: "list-group mb-3" }, s.project_off.map((p) => h("div", { class: "list-group-item d-flex align-items-center" },
                h("span", { class: "flex-fill" }, p),
                h("button", { class: "btn btn-sm", onclick: () => set("project_off_remove", p, reload) }, "Turn back on"))))
            : h("p", { class: "text-secondary" }, "Auto-recall works in every folder."),
          h("form", { class: "d-flex gap-2", onsubmit: (e) => { e.preventDefault(); set("project_off_add", folder.value, reload); } },
            folder, h("button", { class: "btn", type: "submit" }, "Turn off here")))),
        h("div", { class: "mt-3" }),
        A.card("Backups", backups.length
          ? h("div", { class: "table-responsive" }, h("table", { class: "table card-table" },
              h("tbody", null, backups.slice(0, 20).map((b) => h("tr", null,
                h("td", { class: "text-secondary" }, A.when(b.created_at)), h("td", null, A.badge(b.label, "green")),
                h("td", { class: "text-end text-secondary" }, Math.round(b.size / 1024) + " KB"))))))
          : A.empty("database", "No backups yet"),
          h("button", { class: "btn btn-sm", onclick: backupNow }, A.icon("database"), "Back up now")),
        h("p", { class: "text-secondary small mt-3" },
          "Removing old backups, tokens, upgrades and start-over stay console commands " +
          "(python -m amber_memory …)."),
      ];
    },
  };
})(window.Amber);
