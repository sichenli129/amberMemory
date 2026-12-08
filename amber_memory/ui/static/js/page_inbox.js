/* Inbox: proposed memories waiting for the owner, and agents' deletion
   requests. Approving shows the preview first; nothing is written until the
   owner clicks the confirm button in that preview. */
"use strict";

(function (A) {
  const h = A.h;
  const REASONS = {
    not_explicit: "you did not say “remember”", similar: "close to an existing memory",
    replaces: "replaces a memory", reviewer: "found after a session",
    librarian: "from the Librarian", import: "from an imported file",
    unverified: "quote not verified (app without a hook): check it is your words",
  };

  async function approve(p, reload) {
    let preview;
    try { preview = await A.api("preview_proposal", p.id); } catch (e) { return A.fail(e); }
    const body = [A.quote("Save this memory", preview.text)];
    if (preview.old_text) body.push(A.quote("Replacing (kept as the past)", preview.old_text));
    const ok = await A.modal({ title: "Save to amber memory?", body,
      buttons: [{ label: "Cancel", class: "btn", value: false },
                { label: "Save", class: "btn btn-primary", value: true, icon: "check" }] });
    if (!ok) return;
    try {
      await A.api("confirm_proposal", preview.token);
      A.toast("Saved. The memory server adds its meaning vector within a few minutes.");
    } catch (e) { A.fail(e); }
    reload();
  }

  async function reject(p, reload) {
    try { await A.api("reject_proposal", p.id); A.toast("Rejected; its text left the inbox."); }
    catch (e) { A.fail(e); }
    reload();
  }

  function proposalCard(p, reload) {
    return h("div", { class: "card amber-proposal-card mb-3" },
      h("div", { class: "card-body" },
        h("div", { class: "d-flex flex-wrap gap-2 mb-2" },
          A.badge(p.proposed_by, "blue"), A.badge(REASONS[p.reason] || p.reason, "azure"),
          p.event_date ? A.badge("day " + p.event_date, "purple") : null,
          h("span", { class: "text-secondary ms-auto" }, A.when(p.created_at))),
        h("div", { class: "h3 amber-memory-text mb-2" }, p.text),
        A.quote("Because you said", p.evidence),
        p.replaces_text ? A.quote("Replaces", p.replaces_text) : null,
        p.similar_text ? A.quote("Similar to this memory", p.similar_text) : null),
      h("div", { class: "card-footer d-flex gap-2 justify-content-end" },
        h("button", { class: "btn", onclick: () => reject(p, reload) }, A.icon("x"), "Reject"),
        h("button", { class: "btn btn-primary", onclick: () => approve(p, reload) },
          A.icon("check"), "Approve…")));
  }

  async function decideRequest(r, reload) {
    let preview;
    try { preview = await A.api("preview_request", r.id); } catch (e) { return A.fail(e); }
    const hard = preview.action === "hard_delete";
    const body = [
      h("p", null, preview.requested_by + " asks to " +
        (hard ? "delete this memory PERMANENTLY." : "delete this memory (it can be restored).")),
      A.quote("Memory", preview.text),
      preview.reason ? A.quote("Their reason", preview.reason) : null,
      A.notes(preview.notes),
    ];
    const choice = await A.modal({ title: "Deletion request", body, danger: hard,
      buttons: [{ label: "Cancel", class: "btn", value: null },
                { label: "Reject the request", class: "btn", value: "reject" },
                { label: hard ? "Delete forever" : "Delete", class: "btn btn-danger",
                  value: "approve", icon: "trash" }] });
    try {
      if (choice === "approve") {
        await A.api("confirm_request", preview.token);
        A.toast(hard ? "Deleted permanently." : "Deleted (restorable from Memories).");
      } else if (choice === "reject") {
        await A.api("reject_request", r.id);
        A.toast("Rejected. The memory is visible again.");
      }
    } catch (e) { A.fail(e); }
    reload();
  }

  // The Librarian's cards open these same dialogs (librarian_cards.js).
  A.inbox = { approve, reject, decideRequest };

  A.pages.inbox = {
    title: "Inbox", icon: "inbox",
    async render(main, reload) {
      const [proposals, requests] = await Promise.all(
        [A.api("list_proposals"), A.api("list_requests").catch(() => [])]);
      const out = [];
      out.push(h("h3", { class: "mb-3" }, "Proposed memories ", A.badge(String(proposals.length), "blue")));
      if (!proposals.length) {
        out.push(A.card(null, A.empty("inbox", "The inbox is empty",
          "Proposals from Claude Code, the reviewer and the Librarian wait here.")));
      }
      proposals.forEach((p) => out.push(proposalCard(p, reload)));
      if (requests.length) {
        out.push(h("h3", { class: "mt-4 mb-3" }, "Deletion requests ",
                   A.badge(String(requests.length), "red")));
        out.push(A.card(null, h("div", { class: "list-group list-group-flush" },
          requests.map((r) => h("div", { class: "list-group-item" },
            h("div", { class: "row align-items-center" },
              h("div", { class: "col" },
                h("div", { class: "amber-memory-text" }, r.memory_text || "(text unavailable)"),
                h("div", { class: "text-secondary small" },
                  r.requested_by + " · " + (r.action === "hard_delete" ? "permanent" : "soft") +
                  " · " + A.when(r.requested_at))),
              h("div", { class: "col-auto" },
                h("button", { class: "btn btn-outline-danger", onclick: () => decideRequest(r, reload) },
                  "Decide…"))))))));
      }
      return out;
    },
  };
})(window.Amber);
