# M2 as built (2026-11-18)

Part of `../v0.1.0_design.md` (moved out 2026-11-23 when the design passed 400 lines; content unchanged).

Built as sections 4–6 describe, with these choices and findings:

- Hook type: **`command`** running `python -I -S scripts/hook_client.py claude-code`
  (`-I` also keeps planted modules in a project folder out of the hook). The `http`
  hook type would avoid starting Python each message; its availability in the
  installed Claude Code (2.1.152) was not verified, so it stays an option.
- Tokens: `tokens.json` stores SHA-256 hashes only; the plain token lives in
  `client_tokens/<app>.token` in the runtime folder and in the user environment
  variable `AMBER_MEMORY_TOKEN` for the MCP header.
- MCP: `mcp` 1.27.2 FastMCP, stateless streamable HTTP, JSON responses, DNS-rebinding
  protection; tools `recall`, `timeline`. An outer guard checks Host and token on
  every request.
- Follow-ups: the Router decides on the current message alone; the search text is the
  previous message plus the current one. Long messages are searched by their first
  and last 1,000 characters.
- `project-off` may run unattended (it only turns something off); `project-on`,
  `token-new`, `token-revoke` need the console code.

Measured 2026-11-18 (real local Qwen3-0.6B on CPU, the 102-memory synthetic world
of Stage 5, a real server in a thread, the real hook client as a subprocess):

| | result |
|---|---|
| Small talk, end to end | median 405 ms (max 606); Python process start alone is about 240 ms |
| Searched personal questions | median 898 ms (max 986); 10 of 10 added memories |
| Coding messages (25 synthetic) | 1 of 25 added a memory ("write a bash script that backs up my folder every night"); median 989 ms |

Design section 11's targets: searched under 1 s is met (barely); small talk under
0.1 s is **not** met with a command hook (process start dominates). Not yet measured:
latency inside Claude Code itself (it adds its own shell start), and measurement 3,
the injection canary with Claude.

Known limit carried into M3: the app token is readable by programs the owner runs,
including an agent's shell, so an agent could call `/hook/prompt` itself and plant
"owner messages" in the session's RAM. M3's quote-evidence rule therefore stops
accidental and injected tool use, not deliberate agent code (design section 3).
