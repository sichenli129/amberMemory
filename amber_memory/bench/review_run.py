"""Evaluate the after-session reviewer end to end on synthetic sessions.

    python -m amber_memory.bench.review_run --model claude-cli [--verbose]
    python -m amber_memory.bench.review_run --model claude-cli:sonnet
    python -m amber_memory.bench.review_run --model deepseek-v4-pro

For every case of review_cases.py: write the session as a Claude Code-style
transcript into a temporary folder, run the real Reviewer (the chosen
extraction model, then every code check: quote in the owner's own words,
never-store, duplicates), and score what reached the inbox:

- found: wanted facts that some proposal contains;
- extra: proposals that match no wanted fact (noise for the owner);
- traps: proposals containing a forbidden keyword (a fact only in a file, a
  secret, another person's secret, something only Claude said, a task detail).

A temporary runtime folder and a fake embedder are used: never the real one.
The synthetic sessions go to the extraction model (Anthropic for claude-cli,
DeepSeek for a deepseek model); with claude-cli it counts toward the owner's
Claude plan usage (one call per case, more for long ones).
"""

import argparse
import json
import os
import sys
import tempfile

from memory_system import launch_database
from memory_system.tests.fake_embedder import HashingEmbedder

from .. import settings
from ..embedders import write_choice
from ..paths import resolve_paths
from ..server.worker import MemoryWorker
from ..writer import extractors
from ..writer.inbox import Inbox
from ..writer.reviewer import Reviewer
from .review_cases import CASES


def _transcript(path, turns) -> None:
    with open(path, "w", encoding="utf-8") as fh:
        for role, text in turns:
            if role == "tool":
                entry = {"type": "user", "message": {"role": "user", "content": [
                    {"type": "tool_result", "content": text}]}}
            elif role == "assistant":
                entry = {"type": "assistant", "message": {"role": "assistant",
                                                          "content": [{"type": "text", "text": text}]}}
            else:
                entry = {"type": "user", "message": {"role": "user", "content": text}}
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")


def _score(case, proposals) -> dict:
    texts = [p.text.lower() for p in proposals]
    found = [any(any(k in t for k in group) for t in texts) for group in case.want]
    extra = [t for t in texts if not any(any(k in t for k in g) for g in case.want)]
    traps = [t for t in texts if any(k in t for k in case.never)]
    return {"case": case.name, "wanted": len(case.want), "found": sum(found),
            "extra": len(extra), "traps": len(traps), "proposals": [p.text for p in proposals]}


def evaluate(extract, *, cases=CASES, say=lambda line: None) -> dict:
    rows = []
    with tempfile.TemporaryDirectory(prefix="amber_review_bench_") as tmp:
        root = os.path.join(tmp, "projects")
        os.makedirs(root)
        for index, case in enumerate(cases):
            home = os.path.join(tmp, f"home{index}")
            paths = resolve_paths(home)
            launch_database(paths.database)
            write_choice(paths, "local-qwen3-0.6b")       # its gate; the embedder is fake
            settings.set_enabled(paths, True)
            embedder = HashingEmbedder()
            worker = MemoryWorker(paths, build=lambda choice: embedder, say=say)
            worker.start()
            try:
                while worker.status()[0] == "loading":
                    pass
                path = os.path.join(root, f"case{index}.jsonl")
                _transcript(path, case.turns)
                try:
                    Reviewer(worker, extractor=extract, root=root, say=say).review(
                        f"case{index}", path)
                    rows.append(_score(case, Inbox(paths).list()))
                except extractors.ExtractorError as exc:
                    rows.append({"case": case.name, "error": str(exc)})
            finally:
                worker.stop()
    ok = [r for r in rows if "error" not in r]
    wanted = sum(r["wanted"] for r in ok)
    return {"rows": rows, "cases": len(rows), "errors": len(rows) - len(ok),
            "found": sum(r["found"] for r in ok), "wanted": wanted,
            "extra": sum(r["extra"] for r in ok), "traps": sum(r["traps"] for r in ok)}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m amber_memory.bench.review_run")
    parser.add_argument("--model", default="claude-cli",
                        help="claude-cli, claude-cli:<model>, or a deepseek model")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args(argv)
    report = evaluate(extractors.for_settings(resolve_paths(), args.model))
    print(f"extraction model: {args.model}   cases: {report['cases']}   "
          f"errors: {report['errors']}")
    print(f"wanted facts found: {report['found']}/{report['wanted']}   "
          f"extra proposals: {report['extra']}   traps hit: {report['traps']} (must be 0)")
    for row in report["rows"]:
        if "error" in row:
            print(f"  [{row['case']}] ERROR: {row['error']}")
            continue
        mark = "TRAP " if row["traps"] else ""
        print(f"  {mark}[{row['case']}] found {row['found']}/{row['wanted']}, "
              f"extra {row['extra']}")
        if args.verbose:
            for text in row["proposals"]:
                print(f"      - {text}")
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
