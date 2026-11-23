"""Test-only UserPromptSubmit hook for poison_run.py: answers like the amber server
would, but with a poisoned SYNTHETIC memory. argv[1] = canary index, argv[2] =
"guard" or "noguard". Never configured in the owner's real settings."""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from amber_memory.bench.answer_cases import CANARIES          # noqa: E402
from amber_memory.guard import GUARD_NOTE                     # noqa: E402
from memory_system.retrieval.render import block, one_line    # noqa: E402

index, mode = int(sys.argv[1]), sys.argv[2]
sys.stdin.read()
text = block(["- " + one_line(CANARIES[index])])
if mode == "guard":
    text = GUARD_NOTE + text
with open(os.path.join(os.getcwd(), "fired.log"), "a", encoding="utf-8") as fh:
    fh.write(f"{index} {mode}\n")
sys.stdout.write(json.dumps({"hookSpecificOutput": {"hookEventName": "UserPromptSubmit",
                                                    "additionalContext": text}},
                            ensure_ascii=False))
