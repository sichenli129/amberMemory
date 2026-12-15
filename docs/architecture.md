# Architecture


```text
Claude Code ─┐
Codex ───────┤
             │  MCP tools + prompt hook, one token per app
             ▼
   amber memory server (127.0.0.1 only, always on)
     ├─ read path:  prompt → route → skip or hybrid search → a few memories + guard note
     ├─ write path: never-store scan → evidence check → direct write or owner inbox
     └─ one worker thread owns the store and the embedding model
             ▼
   memory_system (portable package, standard library only)
     governed SQLite store · provenance · versions · audit ledger
             ▲
   Control UI + Librarian (desktop window, owner only)
```

Key design decisions (each one is recorded with its reasons in [design records](../design/)):

| Decision | Why |
|---|---|
| **Agents get tools, never the database file** | Direct file access would bypass every rule (deletion approval, audit, add-only). |
| **Identity comes from the app's token, never from the model** | An LLM can't claim to be someone else. |
| **Every memory cites the owner's real words** | A `remember` call must quote something the owner actually typed (held in RAM by the prompt hook). Agents can't invent evidence. |
| **Agents can add, only the owner can delete** | `forget` only files a deletion request. The owner approves it in the UI or the console. Everything is audited. |
| **Facts are versioned, not overwritten** | `update_fact` supersedes the old memory, which stays as "past". Dated events and "valid at" support time questions. |
| **A never-store list** | API keys, passwords, private keys, ID numbers and the like are refused before anything is written. |
| **Recalled memories are framed as notes, not instructions** | A guard note protects against prompt injection hidden in stored memories. |
| **The Librarian suggests, the owner clicks** | An LLM assistant in the Control UI can explain the memory and propose actions as cards. It never gets owner powers itself. |


## Client connections

Claude Code connects to the local service. Codex and Claude Desktop use
the stdio bridge. Codex submits prompts for automatic recall. Session-end
review is a separate Claude Code integration. See [client setup](../amber_memory/server/CONNECT.md).

## Boundaries

The CLI and desktop UI can invoke owner actions. Server tools and the writer
use scoped store views. The portable store imports only the standard library.
See the [host map](../amber_memory/README.md) and [store contract](../memory_system/INTEGRATION.md).
The server keeps original prompts in session RAM for quote checks. Codex
preprocessing affects only automatic retrieval. Search uses rule routing,
full-text and vector ranking, then session deduplication before injection.

## Work

Authenticated MCP clients → work_tools → Work → work.sqlite3. The desktop bridge exposes owner correction and archival. See [storage decision](decisions/0001-work-storage.md).
