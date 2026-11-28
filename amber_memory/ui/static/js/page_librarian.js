/* The Librarian: chat about the memory and this window, import a text file.
   It only suggests: additions and replacements land in the inbox; every other
   suggestion is a card (librarian_cards.js) that opens the normal preview. */
"use strict";

(function (A) {
  const h = A.h;
  const chat = [];          // [{role, text, actions?}], this window only
  let draft = "";           // typed but not sent; kept across page switches (RAM only)
  let waiting = false;      // a reply is on its way

  const thinkingBubble = () => h("div", { class: "amber-msg amber-msg-librarian text-secondary" },
    h("span", { class: "spinner-border spinner-border-sm me-2" }), "The Librarian is reading your memory…");

  function message(m, reload) {
    const bubble = h("div", { class: "amber-msg amber-msg-" + m.role }, m.text || "(no answer text)");
    if (m.role === "owner") return bubble;
    return h("div", { class: "d-flex flex-column align-items-start" }, bubble,
      (m.actions || []).map((a) => A.librarianCard(a, reload)));
  }

  async function send(input, button, log, reload) {
    const text = input.value.trim();
    if (!text || waiting) return;
    chat.push({ role: "owner", text });
    input.value = draft = "";
    button.disabled = waiting = true;
    log.appendChild(message(chat[chat.length - 1], reload));
    log.appendChild(thinkingBubble());
    log.scrollTop = log.scrollHeight;
    try {
      const answer = await A.api("librarian_chat", text);
      chat.push({ role: "librarian", text: answer.reply, actions: answer.actions });
    } catch (e) {
      chat.push({ role: "librarian", text: "⚠ " + e.message });
    }
    waiting = false;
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
      if (waiting) log.appendChild(thinkingBubble());
      const input = h("textarea", { class: "form-control", rows: 2, maxlength: 4000,
        placeholder: "Message the Librarian (Enter to send, Shift+Enter for a new line)" });
      input.value = draft;
      const button = h("button", { class: "btn btn-primary", type: "submit", disabled: waiting },
        A.icon("send"), "Send");
      input.addEventListener("input", () => { draft = input.value; });
      input.addEventListener("keydown", (e) => {
        // Enter sends; Shift+Enter is a new line; Enter that confirms a Chinese
        // input-method word (isComposing) is left to the input method.
        if (e.key === "Enter" && !e.shiftKey && !e.isComposing && e.keyCode !== 229) {
          e.preventDefault(); send(input, button, log, reload);
        }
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
          "The Librarian runs the reviewer's model (Settings), isolated with no tools. It sees a manual of " +
          "amber, what this window shows now (settings, inbox, deletion requests, recent recall log), your " +
          "shared memories and this chat. Its suggestions are cards: nothing changes until you click and " +
          "confirm. The chat is kept only while this window is open."),
      ];
    },
  };
})(window.Amber);
