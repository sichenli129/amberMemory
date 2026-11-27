/* Memories: add by hand, search (full-text), browse, show the evidence, fix
   a typo, delete (soft or permanent), restore. */
"use strict";

(function (A) {
  const h = A.h;
  const state = { query: "", hidden: false };

  async function addMemory(form, reload) {
    const text = form.querySelector("[name=text]").value;
    const day = form.querySelector("[name=day]").value || null;
    const privateTo = form.querySelector("[name=private]").value || null;
    let preview;
    try { preview = await A.api("preview_add", text, day, privateTo); } catch (e) { return A.fail(e); }
    const ok = await A.modal({ title: "Add this memory?", body: [
      A.quote("Memory (" + preview.scope + (preview.day ? ", day " + preview.day : "") + ")", preview.text)],
      buttons: [{ label: "Cancel", class: "btn", value: false },
                { label: "Add", class: "btn btn-primary", value: true, icon: "plus" }] });
    if (!ok) return;
    try {
      await A.api("confirm_add", preview.token);
      form.reset();
      A.toast("Added. The memory server adds its meaning vector within a few minutes.");
    } catch (e) { A.fail(e); }
    reload();
  }

  async function showEvidence(m) {
    let found;
    try { found = await A.api("evidence", m.id); } catch (e) { return A.fail(e); }
    const body = [A.quote("Memory", found.memory.text)];
    if (!found.evidence.length) body.push(h("p", { class: "text-secondary" }, "No evidence is stored."));
    found.evidence.forEach((ev) => body.push(A.quote(
      [ev.role, ev.type, ev.speaker, ev.channel, A.when(ev.at)].filter(Boolean).join(" · "),
      ev.content || "(erased)")));
    await A.modal({ title: "Evidence", body, size: "modal-lg" });
  }

  async function editMemory(m, reload) {
    const area = h("textarea", { class: "form-control", rows: 3, maxlength: 500 });
    area.value = m.text;
    const ok = await A.modal({ title: "Fix this memory's wording", body: [
      h("p", { class: "text-secondary" },
        "For typos and wording only. If the fact itself changed, tell Claude or the Librarian, " +
        "so the old fact is kept as the past."), area],
      buttons: [{ label: "Cancel", class: "btn", value: false },
                { label: "Save", class: "btn btn-primary", value: true, icon: "check" }] });
    if (!ok) return;
    try { await A.api("correct_memory", m.id, area.value, m.version); A.toast("Saved."); }
    catch (e) { A.fail(e); }
    reload();
  }

  async function deleteMemory(m, reload) {
    const choice = await A.modal({ title: "Delete this memory?", body: [
      A.quote("Memory", m.text),
      h("p", { class: "text-secondary" },
        "Delete hides it from every agent and can be undone here. Delete forever removes the text " +
        "for good (its evidence is kept)."), ],
      buttons: [{ label: "Cancel", class: "btn", value: null },
                { label: "Delete forever…", class: "btn btn-outline-danger", value: "hard_delete" },
                { label: "Delete", class: "btn btn-danger", value: "soft_delete", icon: "trash" }] });
    if (!choice) return;
    let preview;
    try { preview = await A.api("preview_delete", m.id, choice); } catch (e) { return A.fail(e); }
    if (choice === "hard_delete" || (preview.notes && preview.notes.length)) {
      const ok = await A.modal({ title: choice === "hard_delete" ? "Delete forever?" : "Delete?",
        danger: choice === "hard_delete", body: [A.quote("Memory", preview.text), A.notes(preview.notes)],
        buttons: [{ label: "Cancel", class: "btn", value: false },
                  { label: choice === "hard_delete" ? "Delete forever" : "Delete",
                    class: "btn btn-danger", value: true, icon: "trash" }] });
      if (!ok) return;
    }
    try { await A.api("confirm_delete", preview.token); A.toast("Deleted."); } catch (e) { A.fail(e); }
    reload();
  }

  async function restore(m, reload) {
    try { await A.api("restore_memory", m.id, m.version); A.toast("Restored."); } catch (e) { A.fail(e); }
    reload();
  }

  function memoryRow(m, reload) {
    const gone = m.deleted || m.archived || m.current === false;
    const scope = m.scope === "shared" ? A.badge("shared", "green") : A.badge("private: " + m.agent, "yellow");
    return h("tr", { class: gone ? "amber-muted-row" : "" },
      h("td", null, h("div", { class: "amber-memory-text" }, m.text),
        h("div", { class: "text-secondary small mt-1" },
          m.event_at ? "day " + m.event_at.slice(0, 10) + " · " : "",
          "added " + A.day(m.created_at),
          m.written_by ? " · by " + m.written_by : "",
          m.score !== undefined ? " · match " + m.score : "")),
      h("td", null, scope, " ",
        m.deleted ? A.badge("deleted", "red") : null,
        m.archived ? A.badge("archived", "secondary") : null,
        m.current === false ? A.badge("old version", "secondary") : null),
      h("td", { class: "amber-actions text-end" },
        h("button", { class: "btn btn-sm btn-ghost-secondary", title: "Evidence",
                      onclick: () => showEvidence(m) }, A.icon("file-text")),
        m.deleted
          ? h("button", { class: "btn btn-sm btn-ghost-success", title: "Restore",
                          onclick: () => restore(m, reload) }, A.icon("arrow-back-up"))
          : [h("button", { class: "btn btn-sm btn-ghost-secondary", title: "Fix wording",
                           onclick: () => editMemory(m, reload) }, A.icon("pencil")),
             h("button", { class: "btn btn-sm btn-ghost-danger", title: "Delete",
                           onclick: () => deleteMemory(m, reload) }, A.icon("trash"))]));
  }

  A.pages.memories = {
    title: "Memories", icon: "brain",
    async render(main, reload) {
      const rows = state.query
        ? await A.api("search_memories", state.query, state.hidden)
        : await A.api("list_memories", state.hidden, 500);
      const form = h("form", { class: "row g-2", onsubmit: (e) => { e.preventDefault(); addMemory(form, reload); } },
        h("div", { class: "col-lg-7" }, h("input", { name: "text", class: "form-control", maxlength: 500,
          placeholder: "A fact about you, e.g. 我对花生过敏", required: true })),
        h("div", { class: "col-lg-2" }, h("input", { name: "day", type: "date", class: "form-control",
          title: "Only for an event on a day" })),
        h("div", { class: "col-lg-2" }, h("input", { name: "private", class: "form-control",
          placeholder: "private to (app)", title: "Leave empty: every app may recall it" })),
        h("div", { class: "col-lg-1" }, h("button", { class: "btn btn-primary w-100", type: "submit" },
          A.icon("plus"), "Add")));
      const search = h("input", { class: "form-control", type: "search", value: state.query,
        placeholder: "Search memories (words, 中文 or English)" });
      const hidden = h("input", { class: "form-check-input", type: "checkbox", checked: state.hidden });
      const find = h("form", { class: "d-flex gap-2 align-items-center", onsubmit: (e) => {
          e.preventDefault(); state.query = search.value.trim(); state.hidden = hidden.checked; reload(); } },
        h("div", { class: "input-icon flex-fill" },
          h("span", { class: "input-icon-addon" }, A.icon("search")), search),
        h("label", { class: "form-check form-switch m-0 text-nowrap" }, hidden,
          h("span", { class: "form-check-label" }, state.query ? "old versions" : "hidden too")),
        h("button", { class: "btn", type: "submit" }, "Search"));
      hidden.addEventListener("change", () => { state.hidden = hidden.checked; reload(); });
      return [
        A.card("Add a memory", h("div", { class: "card-body" }, form)),
        h("div", { class: "my-3" }, find),
        A.card((state.query ? "Matches for “" + state.query + "”" : "All memories") + " (" + rows.length + ")",
          rows.length
            ? h("div", { class: "table-responsive" },
                h("table", { class: "table table-vcenter card-table" },
                  h("thead", null, h("tr", null, h("th", null, "Memory"), h("th", null, "Scope"), h("th", null, ""))),
                  h("tbody", null, rows.map((m) => memoryRow(m, reload)))))
            : A.empty("brain", state.query ? "No matches" : "No memories yet",
                state.query ? "Full-text search looks for the words themselves." : null)),
      ];
    },
  };
})(window.Amber);
