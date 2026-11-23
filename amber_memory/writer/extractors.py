"""The extraction model behind the after-session reviewer: one function,
``extract(system_prompt, conversation) -> reply text``.

Chosen by the setting ``extraction_model``:

- ``claude-cli`` (default) or ``claude-cli:<model>`` (for example
  ``claude-cli:sonnet``): headless Claude Code (`claude -p`) on the owner's
  own sign-in. No API key, no new company: the text goes to Anthropic, which
  already serves these Claude Code sessions. It counts toward the owner's
  Claude plan usage.
- a ``deepseek-...`` model name: the DeepSeek API (key in the runtime
  folder's secrets.json). The text goes to DeepSeek.

The `claude -p` run is isolated so it cannot feed amber memory itself:
an empty temporary working folder with only project settings loaded (so the
owner's user settings, and the amber hooks in them, are not loaded),
``--strict-mcp-config`` (no MCP servers), ``--tools ""`` (no tools),
``--no-session-persistence`` (no transcript), and AMBER_MEMORY_HOOK_OFF=1,
which makes scripts/hook_client.py do nothing even if a hook did run. The
conversation goes in on stdin (Windows limits command-line length).
"""

import json
import os
import shutil
import subprocess
import tempfile

CLI_PREFIX = "claude-cli"
CLI_TIMEOUT_SEC = 300


class ExtractorError(Exception):
    """The extraction model could not be used (not signed in, no key, ...)."""


def for_settings(paths, model_setting: str):
    if model_setting == CLI_PREFIX or model_setting.startswith(CLI_PREFIX + ":"):
        model = model_setting.partition(":")[2] or None
        return claude_cli_extractor(model)
    return deepseek_extractor(paths, model_setting)


def claude_cli_extractor(model=None, *, cli=None, timeout: float = CLI_TIMEOUT_SEC):
    def extract(system_prompt: str, conversation: str) -> str:
        command = cli or shutil.which("claude")
        if not command:
            raise ExtractorError("the `claude` command is not on PATH")
        argv = [command, "-p", "--output-format", "json", "--system-prompt", system_prompt,
                "--setting-sources", "project", "--strict-mcp-config", "--tools", "",
                "--no-session-persistence"]
        if model:
            argv += ["--model", model]
        environment = dict(os.environ, AMBER_MEMORY_HOOK_OFF="1")
        with tempfile.TemporaryDirectory(prefix="amber_reviewer_") as empty:
            done = subprocess.run(argv, input=conversation, cwd=empty, env=environment,
                                  capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", timeout=timeout)
        try:
            outer = json.loads(done.stdout or "")
        except ValueError:
            raise ExtractorError(f"claude -p failed (exit {done.returncode})")
        if outer.get("is_error") or done.returncode != 0:
            raise ExtractorError("claude -p reported an error (signed in?)")
        return str(outer.get("result") or "")
    return extract


def deepseek_extractor(paths, model: str, *, client=None):
    def extract(system_prompt: str, conversation: str) -> str:
        nonlocal client
        if client is None:
            from openai import OpenAI

            from ..embedders.config import load_api_key
            key = load_api_key("deepseek", secrets_path=paths.secrets)
            if not key:
                raise ExtractorError("no DeepSeek key in secrets.json")
            client = OpenAI(api_key=key, base_url="https://api.deepseek.com", timeout=120)
        reply = client.chat.completions.create(
            model=model, temperature=0, max_tokens=2000,
            response_format={"type": "json_object"},
            messages=[{"role": "system", "content": system_prompt},
                      {"role": "user", "content": conversation}])
        return reply.choices[0].message.content or ""
    return extract


def json_object(text: str):
    """The first JSON object in a reply, tolerating ```json fences or prose."""
    text = (text or "").strip()
    try:
        return json.loads(text)
    except ValueError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        return json.loads(text[start:end + 1])
    except ValueError:
        return None
