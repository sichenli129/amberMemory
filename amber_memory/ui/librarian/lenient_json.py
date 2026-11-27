"""Reading the Librarian's JSON when the model put plain double quotes inside a
text value, as in "reply": "内容都是"萨摩耶"。" (seen 1 in 3 on 2026-11-28 with
`claude -p`). A quote inside a string counts as closing it only when the next
non-space character is , : } ] or the end; any other quote is escaped."""

from ...writer import extractors


def parse(text: str):
    data = extractors.json_object(text)
    if data is not None:
        return data
    start, end = (text or "").find("{"), (text or "").rfind("}")
    if start == -1 or end <= start:
        return None
    return extractors.json_object(_repair(text[start:end + 1]))


def _repair(text: str) -> str:
    out, inside, i = [], False, 0
    while i < len(text):
        ch = text[i]
        if inside and ch == "\\":
            out.append(text[i:i + 2])
            i += 2
            continue
        if ch == '"':
            if not inside:
                inside = True
            else:
                rest = text[i + 1:].lstrip()
                if not rest or rest[0] in ",:}]":
                    inside = False
                else:
                    out.append('\\"')
                    i += 1
                    continue
        out.append(ch)
        i += 1
    return "".join(out)
