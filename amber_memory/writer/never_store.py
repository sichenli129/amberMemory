"""The never-store check (design topic 6): spot secret-shaped text before writing.

``scan(text)`` returns findings; ``mask(text)`` replaces them with "[hidden]".

Blocked, never stored (topic 6, row 1): API keys and tokens of known shapes,
private-key blocks, bearer/JWT tokens, "password: ..." / "密码是 ...", one-time
codes after "验证码 / verification code / OTP", payment-card numbers (Luhn
check), Chinese resident ID numbers, passport numbers after a passport word.

This is pattern matching, so it errs towards blocking and still misses
secrets with no recognisable shape. The other two rows of the list (other
people's secrets, orders to the AI) cannot be judged by patterns: the writers'
instructions and the owner's inbox cover them.
"""

import re
from dataclasses import dataclass

_PATTERNS = (
    ("api key", re.compile(r"\b(?:sk|pk|rk)-[A-Za-z0-9_-]{16,}")),
    ("api key", re.compile(r"\b(?:ghp|gho|ghu|ghs|github_pat)_[A-Za-z0-9_]{20,}")),
    ("api key", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
    ("api key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("api key", re.compile(r"\bAIza[0-9A-Za-z_-]{30,}")),
    ("private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("token", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/=-]{16,}")),
    ("token", re.compile(r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{4,}")),
    ("password", re.compile(
        r"(?i)(?:password|passwd|pwd|passcode|密码|口令)\s*(?:is|是|为|[:：=])\s*\S+")),
    ("one-time code", re.compile(
        r"(?i)(?:验证码|校验码|verification code|otp|2fa code)\s*(?:is|是|为|[:：])?\s*\d{4,8}")),
    ("id number", re.compile(r"(?<!\d)\d{6}(?:19|20)\d{2}(?:0[1-9]|1[0-2])"
                             r"(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?![\dXx])")),
    ("passport number", re.compile(
        r"(?i)(?:passport|护照)[^\n]{0,12}?\b[A-Z]{1,2}\d{6,9}\b")),
)
_CARD = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")


@dataclass(frozen=True)
class Finding:
    kind: str
    start: int
    end: int


def _luhn(digits: str) -> bool:
    total, double = 0, False
    for ch in reversed(digits):
        n = int(ch)
        if double:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
        double = not double
    return total % 10 == 0


def scan(text) -> list:
    """Secret-shaped spans in ``text`` (empty list: nothing found)."""
    if not isinstance(text, str) or not text:
        return []
    found = [Finding(kind, m.start(), m.end())
             for kind, pattern in _PATTERNS for m in pattern.finditer(text)]
    for m in _CARD.finditer(text):
        digits = re.sub(r"\D", "", m.group(0))
        if 13 <= len(digits) <= 19 and _luhn(digits):
            found.append(Finding("card number", m.start(), m.end()))
    return sorted(found, key=lambda f: (f.start, f.end))


def mask(text: str) -> str:
    """``text`` with every finding replaced by "[hidden]"."""
    if not isinstance(text, str):
        return text
    out, last = [], 0
    for f in scan(text):
        if f.start < last:
            continue
        out.append(text[last:f.start])
        out.append("[hidden]")
        last = f.end
    out.append(text[last:])
    return "".join(out)


def kinds(text) -> list:
    """The kinds found, without the text itself (safe to log or show)."""
    return sorted({f.kind for f in scan(text)})
