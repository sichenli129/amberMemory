/* The frame: sidebar, page switching by #hash, light/dark following Windows. */
"use strict";

(function (A) {
  const h = A.h;
  const ORDER = ["overview", "inbox", "memories", "work", "librarian", "records", "settings"];
  const badges = {};

  function theme() {
    const dark = window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
    document.documentElement.setAttribute("data-bs-theme", dark ? "dark" : "light");
  }

  function buildNav() {
    const list = A.clear(document.getElementById("nav-list"));
    for (const name of ORDER) {
      const page = A.pages[name];
      if (!page) continue;
      badges[name] = h("span", { class: "badge bg-red text-red-fg d-none" });
      list.appendChild(h("li", { class: "nav-item" },
        h("a", { class: "nav-link", href: "#" + name, "data-page": name },
          h("span", { class: "nav-link-icon" }, A.icon(page.icon)),
          h("span", { class: "nav-link-title" }, page.title), badges[name])));
    }
  }

  A.refreshBadges = function (s) {
    const waiting = (s.inbox || 0) + (s.pending_requests || 0);
    if (badges.inbox) {
      badges.inbox.textContent = String(waiting);
      badges.inbox.classList.toggle("d-none", waiting === 0);
    }
    const foot = document.getElementById("nav-foot");
    foot.textContent = s.server_running ? "memory server running" : "memory server not running";
  };

  let current = 0;
  async function show() {
    const name = (location.hash || "#overview").slice(1);
    const page = A.pages[name] || A.pages.overview;
    const mine = ++current;
    document.querySelectorAll(".navbar-vertical .nav-link").forEach((a) =>
      a.classList.toggle("active", a.getAttribute("data-page") === name));
    document.getElementById("page-title").textContent = page.title;
    document.getElementById("page-pretitle").textContent = "amber memory";
    const main = A.clear(document.getElementById("main"));
    main.appendChild(A.loading());
    const reload = () => { if (mine === current) show(); };
    let nodes;
    try { nodes = await page.render(main, reload); } catch (e) { nodes = [A.errorBox(e)]; }
    if (mine !== current) return;            // the owner moved on meanwhile
    A.append(A.clear(main), [nodes]);
    if (name !== "overview") A.api("status").then(A.refreshBadges).catch(() => {});
  }

  theme();
  if (window.matchMedia) window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", theme);
  buildNav();
  window.addEventListener("hashchange", show);
  show();
})(window.Amber);
