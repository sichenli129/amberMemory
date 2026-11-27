/* Overview: counts and the state of every part, at a glance. */
"use strict";

(function (A) {
  const h = A.h;

  function stat(label, value, iconName, color, hash) {
    return h("div", { class: "col-sm-6 col-lg-3" },
      h("a", { class: "card card-sm card-link amber-stat", href: hash },
        h("div", { class: "card-body" },
          h("div", { class: "row align-items-center" },
            h("div", { class: "col-auto" },
              h("span", { class: "avatar bg-" + color + "-lt" }, A.icon(iconName))),
            h("div", { class: "col" },
              h("div", { class: "h1" }, value === null ? "–" : String(value)),
              h("div", { class: "text-secondary" }, label))))));
  }

  function row(label, value, good) {
    const dot = good === null ? "" : (good ? "status-green" : "status-red");
    return h("div", { class: "datagrid-item" },
      h("div", { class: "datagrid-title" }, label),
      h("div", { class: "datagrid-content" },
        dot ? h("span", { class: "status-dot status-dot-animated " + dot + " me-2" }) : null,
        value));
  }

  A.pages.overview = {
    title: "Overview", icon: "layout-dashboard",
    async render(main) {
      const s = await A.api("status");
      A.refreshBadges(s);
      const server = s.server_running
        ? "running on 127.0.0.1:" + s.server_port + (s.server_memory ? " — memory " + s.server_memory : "")
        : "not running";
      const recall = s.auto_recall + (s.auto_recall !== s.auto_recall_effective
        ? " (not in effect: the switch is off)" : "");
      const reviewer = (s.reviewer ? "on" : "off") +
        (s.reviewer && !s.reviewer_effective ? " (not in effect: the switch is off)" : "") +
        " — " + s.reviewer_model;
      return [
        h("div", { class: "row row-deck row-cards mb-3" },
          stat("current memories", s.memories_current, "brain", "orange", "#memories"),
          stat("waiting in the inbox", s.inbox, "inbox", "blue", "#inbox"),
          stat("deletion requests", s.pending_requests, "trash", "red", "#inbox"),
          stat("backups", s.backups, "database", "green", "#settings")),
        A.card("How amber is doing", h("div", { class: "card-body" },
          h("div", { class: "datagrid" },
            row("Database", s.database_state, s.database_state === "healthy"),
            row("Memory server", server, s.server_running),
            row("Main switch", s.kill_switch ? "forced off by AMBER_MEMORY"
              : (s.enabled ? "on" : "off"), s.enabled && !s.kill_switch),
            row("Agents may use amber", s.agents_may_use ? "yes" : "no", s.agents_may_use),
            row("Auto-recall", recall, null),
            row("After-session reviewer", reviewer, null),
            row("Owner's time", s.timezone + " — " + s.owner_time, null),
            row("Apps with a token", s.apps.length ? s.apps.join(", ") : "none", null),
            row("Stored memories", s.memories_stored === null ? "–"
              : s.memories_stored + " (including old versions and deleted)", null),
            row("Runtime folder", s.home, null)))),
      ];
    },
  };
})(window.Amber);
