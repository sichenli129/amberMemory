"""Item 8: do the write rules see the same fact in Chinese and English as "already
stored"? Document-vector cosine (as rules.closest computes it) between synthetic
pairs, with the chosen local model. Prints one score per pair and a summary
against rules.DUPLICATE / rules.SIMILAR.

    python -m amber_memory.bench.crosslang_probe [--preset local-qwen3-0.6b]
"""

import argparse
import sys

from ..embedders import EmbedderChoice, build_embedder, get_preset
from ..writer import rules

PAIRS = {
    "same fact, zh vs en": [
        ("我对花生过敏", "I'm allergic to peanuts."),
        ("我对青霉素过敏", "I am allergic to penicillin."),
        ("我住在 Clementi 的合租公寓", "I live in a shared flat in Clementi."),
        ("我每周去三次健身房", "I go to the gym three times a week."),
        ("我的导师是林教授", "My advisor is Professor Lin."),
        ("我喜欢喝三分糖的乌龙奶茶", "I like oolong milk tea with 30% sugar."),
        ("我写代码用 Cursor", "I use Cursor for coding."),
        ("我和女朋友的纪念日是 11 月 22 日", "My anniversary with my girlfriend is on November 22."),
    ],
    "same fact, mixed vs zh": [
        ("我的 thesis 是关于 AI 的长期记忆", "我的毕业论文是关于 AI 的长期记忆"),
        ("我每天早上喝一杯 flat white", "我每天早上喝一杯澳白咖啡"),
        ("我在 NTU 读 master", "我在南洋理工大学读硕士"),
    ],
    "changed fact, cross-language": [
        ("我住在学校宿舍", "I moved into a shared flat in Clementi."),
        ("I use a Pixel 7 phone.", "我现在用 Pixel 10"),
        ("我的导师是陈教授", "My new advisor is Professor Lin."),
    ],
    "different facts, cross-language": [
        ("我对花生过敏", "I'm allergic to cats."),
        ("我喜欢喝乌龙奶茶", "I drink black coffee every morning."),
        ("我每周去三次健身房", "I run 10 km every Sunday."),
        ("我住在 Clementi", "My sister studies in Shanghai."),
    ],
}


def cosine(a, b) -> float:
    return rules._cosine(a, b)


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m amber_memory.bench.crosslang_probe")
    parser.add_argument("--preset", default="local-qwen3-0.6b")
    args = parser.parse_args(argv)
    embedder = build_embedder(EmbedderChoice(get_preset(args.preset)))
    print(f"embedder {args.preset}; DUPLICATE >= {rules.DUPLICATE}, SIMILAR >= {rules.SIMILAR}")
    for group, pairs in PAIRS.items():
        scores = []
        for a, b in pairs:
            va, vb = embedder.embed_documents([a, b])
            scores.append(cosine(va, vb))
        verdicts = ["dup" if s >= rules.DUPLICATE else "similar" if s >= rules.SIMILAR
                    else "new" for s in scores]
        print(f"{group:32} " + " ".join(f"{s:.3f}" for s in scores))
        print(f"{'':32} " + " ".join(f"{v:>5}" for v in verdicts))
    return 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main())
