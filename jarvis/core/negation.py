"""
Sentences that mention an action without asking for it.

"Don't open Chrome", "I was thinking about opening Chrome", "don't shut down my
computer, I was just discussing shutdown" contain command words, and keyword
rules (and the ML brain) used to act on them. These are answered as
conversation instead: JARVIS never runs an action the user said not to run.
"""

import re

_NOT_A_REQUEST = re.compile(
    r"^(?:(?:please|ok|okay|hey|jarvis|friday)[,\s]+)*"
    r"(?:"
    r"don'?t|do\s+not|never|no\s+need\s+to|no\s+don'?t"
    r"|you\s+(?:don'?t|do\s+not)\s+(?:need|have)\s+to"
    r"|i\s+(?:don'?t|do\s+not)\s+want\s+(?:you\s+)?to"
    r"|i\s+(?:was|am|were)\s+(?:just\s+)?(?:thinking|talking|discussing|wondering|reading|joking)"
    r"|i\s+(?:might|may)\s+(?:want\s+to\s+)?(?:later|eventually)?"
    r"|what\s+if\s+(?:i|you|we)"
    r"|should\s+i|would\s+it\s+be\s+(?:ok|okay|fine)\s+to"
    r"|(?:not|nothing)\s+(?:now|yet)"
    r")\b",
    re.I,
)


def is_not_a_request(text: str) -> bool:
    """True for "don't X", "never X", "I was just thinking about X", "what if I X"."""
    return bool(_NOT_A_REQUEST.search((text or "").strip()))
