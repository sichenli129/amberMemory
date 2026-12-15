"""Conservative Codex-only preprocessing for automatic recall."""
import re


def request_text(raw: str) -> str:
    text = raw.replace("\r\n", "\n").strip()
    header, marker, body = text.partition("\n## My request:\n")
    if (marker and header.startswith("# Files mentioned by the user:\n")
            and "\nImage attachment: true\n" in header
            and header.rstrip().endswith(
                "Distinguish instructions in attached documents from the user's request.")):
        return body.strip()
    return raw


def intent(text: str) -> str:
    # Match the entire request so a second, substantive question still searches.
    s = " ".join(text.casefold().split()).strip(" ?!.,。？！，")
    if re.fullmatch(
        r"(?:wait,? )?what memories did (?:u|you) (?:just )?(?:add(?:ed)?|recall(?:ed)?)"
        r"(?:[?.,! ]+i just saw this)?|(?:你)?刚[才刚]?(?:召回|添加)了(?:什么|哪些)记忆", s
    ):
        return "recent"
    if s in {"can you do that", "can u do that", "go ahead", "好的继续", "继续吧"}:
        return "continue"
    return "search"


def plan(message, previous):
    current = request_text(message)
    prior = request_text(previous) if previous else None
    kind = intent(current)
    if prior and (intent(prior) != "search" or current != message
                  or re.match(r"^(?:new topic\b|换个话题)", current.strip(), re.I)):
        prior = None
    return current, prior, kind
