/* Recall log: what automatic recall gave agents, message by message (the log
   keeps ids only; the text shown is looked up now). And the server log. */
"use strict";

(function (A) {
  const h = A.h;
  const COLORS = { injected: "green", shadow: "azure", nothing: "secondary", skipped: "secondary" };

  A.pages.records = {
    title: "Recall log", icon: "history",
    async render() {
      const [rows, log] = await Promise.all([A.api("recall_log", 100), A.api("server_log", 80)]);
      const table = rows.length
        ? h("div", { class: "table-responsive" }, h("table", { class: "table table-vcenter card-table" },
            h("thead", null, h("tr", null, h("th", null, "When"), h("th", null, "App"),
              h("th", null, "Outcome"), h("th", null, "Memories given"), h("th", { class: "text-end" }, "Cost"))),
            h("tbody", null, rows.map((r) => h("tr", null,
              h("td", { class: "text-nowrap text-secondary" }, A.when(r.at)),
              h("td", null, r.agent || ""),
              h("td", null, A.badge(r.outcome || "?", COLORS[r.outcome] || "secondary"),
                r.mode ? h("div", { class: "small text-secondary" }, r.mode + (r.route ? " · " + r.route : "")) : null,
                r.detail ? h("div", { class: "small text-secondary" }, r.detail) : null),
              h("td", null, r.memories.length
                ? h("ul", { class: "amber-notes" }, r.memories.map((m) => h("li", null,
                    m.text || "(no longer in the database)",
                    m.why ? h("span", { class: "text-secondary" }, " — " + m.why) : null)))
                : h("span", { class: "text-secondary" }, "none")),
              h("td", { class: "text-end text-nowrap text-secondary" },
                (r.tokens || 0) + " tokens", h("div", null, (r.ms === undefined ? "?" : r.ms) + " ms")))))))
        : A.empty("history", "Nothing logged yet", "Each message to Claude Code adds a line here.");
      return [
        A.card("Recall for recent messages", table),
        h("div", { class: "mt-3" }),
        A.card("Memory server log (last lines; states and counts only, never text)",
          h("div", { class: "card-body" }, log.length
            ? h("pre", { class: "mb-0" }, log.join("\n"))
            : h("span", { class: "text-secondary" }, "No server log yet."))),
      ];
    },
  };
})(window.Amber);
