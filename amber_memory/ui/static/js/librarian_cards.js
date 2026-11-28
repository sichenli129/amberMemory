/* The Librarian's suggestion cards. Every card is only a suggestion: a click
   opens the window's normal preview or confirmation (the Inbox page's own
   dialogs for proposals and requests), and nothing changes before that. */
"use strict";

(function (A) {
  const h = A.h;
  const SETTING_LABELS = {
    enabled: "Main switch", auto_recall: "Auto-recall", reviewer: "After-session reviewer",
    reviewer_model: "Reviewer and Librarian model", timezone: "Timezone",
    project_off_add: "Turn auto-recall off in a folder",
    project_off_remove: "Turn auto-recall back on in a folder",
  };
  const PAGE_TITLES = { overview: "Overview", inbox: "Inbox", memories: "Memories",
    librarian: "Librarian", records: "Recall log", settings: "Settings" };

  const shown = (v) => v === true ? "on" : v === false ? "off" : String(v);

  async function confirmThen(title, body, label, run, done, reload) {
    const ok = await A.modal({ title, body, buttons: [
      { label: "Cancel", class: "btn", value: false },
      { label, class: "btn btn-primary", value: true, icon: "check" }] });
    if (!ok) return;
    try { await run(); done(); } catch (e) { A.fail(e); }
    reload();
  }

  async function deleteSuggested(action, reload) {
    let preview;
    try { preview = await A.api("preview_delete", action.memory_id, "soft_delete"); }
    catch (e) { return A.fail(e); }
    const ok = await A.modal({ title: "Delete this memory?", body: [
      A.quote("Memory", preview.text), action.why ? A.quote("The Librarian's reason", action.why) : null,
      A.notes(preview.notes),
      h("p", { class: "text-secondary" }, "It can be restored from Memories.")],
      buttons: [{ label: "Cancel", class: "btn", value: false },
                { label: "Delete", class: "btn btn-danger", value: true, icon: "trash" }] });
    if (!ok) return;
    try { await A.api("confirm_delete", preview.token); action.done = true; A.toast("Deleted."); }
    catch (e) { A.fail(e); }
    reload();
  }

  function button(text, iconName, onclick, cls) {
    return h("button", { class: "btn btn-sm " + (cls || ""), onclick }, A.icon(iconName), text);
  }

  // kind -> { label, body(action), foot(action, reload) }
  const KINDS = {
    add: { label: "New memory",
      body: (a) => [A.quote("Memory", a.text)],
      foot: () => h("a", { class: "btn btn-sm", href: "#inbox" }, A.icon("inbox"), "In the inbox — review there") },
    replace: { label: "Replace a memory",
      body: (a) => [A.quote("Now", a.memory_text), A.quote("Would become", a.text)],
      foot: () => h("a", { class: "btn btn-sm", href: "#inbox" }, A.icon("inbox"), "In the inbox — review there") },
    delete: { label: "Delete a memory",
      body: (a) => [A.quote("Memory", a.memory_text)],
      foot: (a, reload) => button("Delete…", "trash", () => deleteSuggested(a, reload), "btn-outline-danger") },
    setting: { label: "Change a setting",
      body: (a) => [h("div", { class: "fw-medium" }, SETTING_LABELS[a.name] || a.name),
        h("div", { class: "text-secondary" }, (a.current === null || a.current === undefined
          ? "" : shown(a.current) + " → ") + shown(a.value))],
      foot: (a, reload) => button("Apply…", "settings", () => confirmThen(
        "Change this setting?", [h("p", null, (SETTING_LABELS[a.name] || a.name) + ": " +
          (a.current === null || a.current === undefined ? "" : shown(a.current) + " → ") + shown(a.value))],
        "Apply", () => A.api("set_setting", a.name, a.value),
        () => { a.done = true; A.toast("Saved."); }, reload)) },
    approve_proposal: { label: "Approve a proposal",
      body: (a) => [A.quote("Proposed memory", a.text)],
      foot: (a, reload) => button("Approve…", "check", () => A.inbox.approve({ id: a.proposal_id }, reload), "btn-primary") },
    reject_proposal: { label: "Reject a proposal",
      body: (a) => [A.quote("Proposed memory", a.text)],
      foot: (a, reload) => button("Reject…", "x", () => confirmThen("Reject this proposal?",
        [A.quote("Proposed memory", a.text)], "Reject",
        () => A.api("reject_proposal", a.proposal_id), () => { a.done = true; A.toast("Rejected."); }, reload)) },
    decide_request: { label: "Decide a deletion request",
      body: (a) => [A.quote("Memory", a.text)],
      foot: (a, reload) => button("Decide…", "trash", () => A.inbox.decideRequest({ id: a.request_id }, reload), "btn-outline-danger") },
    backup: { label: "Make a backup",
      body: () => [h("div", { class: "text-secondary" }, "A verified copy of the database; old backups stay.")],
      foot: (a, reload) => button("Back up…", "database", () => confirmThen("Back up now?", [],
        "Back up", async () => { const b = await A.api("backup_now"); A.toast("Backup written and verified: " + b.file); },
        () => { a.done = true; }, reload)) },
    open_page: { label: "Open a page",
      body: () => [],
      foot: (a) => h("a", { class: "btn btn-sm", href: "#" + a.page }, A.icon("layout-dashboard"),
        "Open " + (PAGE_TITLES[a.page] || a.page)) },
  };

  A.librarianCard = function librarianCard(action, reload) {
    const kind = KINDS[action.kind];
    if (!kind) return null;
    let foot;
    if (action.error) foot = h("div", { class: "text-danger small" }, action.error);
    else if (action.done) foot = A.badge("done", "secondary");
    else foot = kind.foot(action, reload);
    return h("div", { class: "card card-sm amber-proposal-card mt-2" }, h("div", { class: "card-body" },
      h("div", { class: "subheader mb-1" }, kind.label + " · suggested by the Librarian"),
      kind.body(action),
      action.why ? h("div", { class: "text-secondary small mb-2" }, action.why) : null,
      h("div", { class: "mt-2" }, foot)));
  };
})(window.Amber);
