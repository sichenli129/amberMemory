/* The Librarian: chat about the memory, import a text file. It only
   suggests: additions and replacements land in the inbox; deletions are cards
   that open the normal delete preview. */
"use strict";

(function (A) {
  const h = A.h;
  const chat = [];          // [{role, text, actions?}], this window only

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

  function actionCard(action, reload) {
    const label = { add: "New memory", replace: "Replace a memory", delete: "Delete a memory" }[action.kind];
    let foot;
    if (action.error) foot = h("div", { class: "text-danger small" }, action.error);
    else if (action.kind === "delete") {
      foot = action.done ? A.badge("deleted", "secondary")
        : h("button", { class: "btn btn-sm btn-outline-danger", onclick: () => deleteSuggested(action, reload) },
            A.icon("trash"), "Delete…");
    } else {
      foot = h("a", { class: "btn btn-sm", href: "#inbox" }, A.icon("inbox"), "In the inbox — review there");
    }
    return h("div", { class: "card card-sm amber-proposal-card mt-2" }, h("div", { class: "card-body" },
      h("div", { class: "subheader mb-1" }, label),
      action.memory_text ? A.quote(action.kind === "delete" ? "Memory" : "Now", action.memory_text) : null,
      action.text ? A.quote(action.kind === "replace" ? "Would become" : "Memory", action.text) : null,
      action.why ? h("div", { class: "text-secondary small mb-2" }, action.why) : null,
      foot));
  }

  function message(m, reload) {
    const bubble = h("div", { class: "amber-msg amber-msg-" + m.role }, m.text || "(no answer text)");
    if (m.role === "owner") return bubble;
    return h("div", { class: "d-flex flex-column align-items-start" }, bubble,
      (m.actions || []).map((a) => actionCard(a, reload)));
  }

  async function send(input, button, log, reload) {
    const text = input.value.trim();
    if (!text) return;
    chat.push({ role: "owner", text });
    input.value = "";
    button.disabled = true;
    log.appendChild(message(chat[chat.length - 1], reload));
    const thinking = h("div", { class: "amber-msg amber-msg-librarian text-secondary" },
      h("span", { class: "spinner-border spinner-border-sm me-2" }), "The Librarian is reading your memory…");
    log.appendChild(thinking);
    log.scrollTop = log.scrollHeight;
    try {
      const answer = await A.api("librarian_chat", text);
      chat.push({ role: "librarian", text: answer.reply, actions: answer.actions });
    } catch (e) {
      chat.push({ role: "librarian", text: "⚠ " + e.message });
    }
    reload();
  }

  async function importFile(button, reload) {
    button.disabled = true;
    A.toast("Choose a .txt or .md file. The Librarian reads it and proposes memories to the inbox.", "info");
    try {
      const r = await A.api("librarian_import");
      if (!r.cancelled) {
        chat.push({ role: "librarian", text: "From " + r.file + ": " + r.proposals +
          " proposal(s) are waiting in the inbox (" + r.dropped + " suggestion(s) dropped by the checks)." });
      }
    } catch (e) { A.fail(e); }
    reload();
  }

  A.pages.librarian = {
    title: "Librarian", icon: "books",
    async render(main, reload) {
      const log = h("div", { class: "amber-chat" });
      if (!chat.length) {
        log.appendChild(A.empty("books", "Ask the Librarian about your memory",
          "For example: “我的记忆里有重复的吗？”, “What do you know about my studies?”, " +
          "or “我已经搬到 Clementi 了，帮我更新”. It only suggests; you decide in the inbox."));
      }
      chat.forEach((m) => log.appendChild(message(m, reload)));
      const input = h("textarea", { class: "form-control", rows: 2, maxlength: 4000,
        placeholder: "Message the Librarian (Ctrl+Enter to send)" });
      const button = h("button", { class: "btn btn-primary", type: "submit" }, A.icon("send"), "Send");
      input.addEventListener("keydown", (e) => {
        if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); send(input, button, log, reload); }
      });
      const form = h("form", { class: "d-flex gap-2 align-items-end mt-3",
        onsubmit: (e) => { e.preventDefault(); send(input, button, log, reload); } }, input, button);
      const importButton = h("button", { class: "btn", onclick: () => importFile(importButton, reload) },
        A.icon("file-import"), "Import a text file…");
      const clearButton = h("button", { class: "btn btn-ghost-secondary", onclick: async () => {
        chat.length = 0; try { await A.api("librarian_clear"); } catch (e) { A.fail(e); } reload(); } },
        A.icon("refresh"), "New chat");
      setTimeout(() => { log.scrollTop = log.scrollHeight; input.focus(); }, 0);
      return [
        A.card("Chat", h("div", { class: "card-body" }, log, form), [importButton, clearButton]),
        h("p", { class: "text-secondary small mt-3" },
          "The Librarian runs the reviewer's model (Settings), isolated with no tools. It sees your shared " +
          "memories and this chat; the chat is kept only while this window is open."),
      ];
    },
  };
})(window.Amber);
