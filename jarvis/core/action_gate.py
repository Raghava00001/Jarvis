"""
Is the user asking for this, now?

A command router (keyword rules, the ML brain or an LLM) says WHICH feature a
sentence is about. That isn't the same as being asked to run it: "lock the
screen, wait, no don't", "how do I turn on Bluetooth?" and "Kevin shut down the
computer" all name a feature nobody asked for. This gate sits between whatever
picked the feature and the feature itself, so it works with any of them.

    decide(text, feature, says_now=None) -> "act" | "ask" | "none"

  * It is plain code: a router can propose, never overrule it.
  * Read-only features always run.
  * High and critical risk (messages, email, power) never return "act":
    the best a router can get is "ask".
  * Medium risk acts only if nothing suggests the sentence isn't a request.
    Two signals are used: wording (cue(), below) and, if the router is an LLM,
    its own answer to "is this being asked for now?" (says_now). If both object
    nothing runs; if one does, JARVIS asks.

Risk levels are in core/permissions.py; evaluation in experiments/.
"""

import re

from jarvis.core.negation import is_not_a_request
from jarvis.core.permissions import HIGH, LOW, at_least, risk_of

# Medium risk in the activity log because they look at the screen or open a
# browser, but asking a question is exactly how they are used
QUESTION_FEATURES = {"search", "web_search", "ocr", "read_screen", "read_screen_text", "screen_question",
                     "remember", "remember_this"}

_WAKE = re.compile(r"^(?:(?:hey|ok|okay|yo|hi|please|so|um|uh|well|hmm+|oh|yeah|and|like)[\s,.!]+|(?:jarvis|friday)[\s,.!]*)+", re.I)

# "don't forget to ...", "why don't you ...", "can't sleep": negative words in real requests
_NOT_NEGATION = re.compile(
    r"\b(?:don'?t|do not|never|dont) (?:let (?:me|it|the)|forget|worry|want to (?:miss|forget|be late|oversleep|hear|see|lose)|ask|trust|wait up)\b"
    r"|\bwhy (?:don'?t|won'?t|not)\b|\b(?:could|can|would|will) you not (?:just )?let\b|\bno (?:rush|worries|joke|problem|more)\b", re.I)
_NEGATED = re.compile(
    r"\b(?:don'?t|do not|dont|never|please not) (?:you dare |ever |even |actually |bother )?(?:to )?(?!know\b|think\b|like\b|have\b|need\b|mind\b|feel\b)\w+"
    r"|\b(?:don'?t|do not|dont)\s*[.!]*$"
    r"|\b(?:should ?n[o']t|should not|must ?n[o']t|need ?n[o']t|not to be|rather you didn'?t|if you did not|if you didn'?t)\b"
    r"|\b(?:no need|no reason|hold off|refrain|avoid|absolutely not|not now|isn'?t necessary|off the table|under no circumstances|last thing i want)\b"
    r"|\bi (?:do not|don'?t|dont) (?:want|need) (?:you|a|an|any|the)\b|\bnot (?:something i want|asking you)\b"
    r"|\b(?:can|could) you not\b|\bleave (?:it|the|my) .*\b(?:alone|as (?:it|they)|where|exactly)\b|\bkeep (?:it|the|my)\b.*\b(?:open|on|playing|as)\b", re.I)
_RETRACTED = re.compile(
    r"[\s,.!?;:\u2026-](?:never ?mind|nvm|forget (?:it|that|i said|the whole)|scratch that|cancel(?: that)?(?=[\s,.!]*$|,)|ignore (?:that|me)|changed my mind|"
    r"on second thoughts?|don'?t bother|just kidding|no wait|wait,? no|hang on,? (?:no|don'?t)|no,? hold on|won'?t be necessary|do nothing|"
    r"actually,? (?:no\b|leave|don'?t|you know what)|or rather,? don'?t|not yet)", re.I)
_UNDECIDED = re.compile(
    r"^(?:should (?:i|we)|do you (?:think|reckon)|you reckon|would it|would that|is it (?:bad|ok|okay|rude|worth|better|weird|safe)|are .+ (?:helpful|worth)|suppose|supposing|"
    r"what if|what would happen|if i|maybe|perhaps|not sure|thinking about|can'?t decide|what'?s your (?:take|opinion)|part of me|some people|do people)\b"
    r"|\bi (?:wonder|might|may|suppose|guess i|could always|should probably|can'?t decide|keep going back)\b|\bi(?:'m| am| was|'ve been)(?: just| kind of| kinda)? (?:wondering|thinking|debating|"
    r"considering|tempted|toying|in two minds|torn|not sure)\b|\bwondering (?:if|whether)\b|\b(?:maybe|perhaps) i\b|\bwhat do you (?:think|reckon)\b|\bin your opinion\b|\bdo you agree\b"
    r"|\bwould it (?:be|make)\b|\bcould be worth\b", re.I)
_EXPLAIN = re.compile(
    r"^(?:how|why|when|where|which|who|what|what'?s|does|do|did|is|are|was|were|has|have)\b(?!.*\b(?:please|for me)\b)"
    r"|\bhow (?:do|does|did|would|can|could|to|come)\b|\b(?:explain|tell me) (?:how|why|what)\b|\bis there a (?:way|shortcut)\b|\bcan i (?:still )?\w+", re.I)
_DID = (r"(?:opened|closed|set|turned|muted|unmuted|paused|played|skipped|sent|emailed|messaged|texted|locked|restarted|rebooted|shut|took|added|cranked|dimmed|"
        r"went off|popped up|connected|disconnected|deleted|wrote|written|switched|put|forgot|asked|told|said|says|keeps?|always|used to|wants?|left)")
_REPORTED = re.compile(
    r"^(?:i|we|he|she|they|it|you|my|our|his|her|their|the|that|this|a|an|someone|somebody|everyone|nobody|mom|mum|dad|grandma|grandpa|[A-Z][a-z]+)\b"
    r"(?:'d|'ve|'s)?(?: (?!and\b|so\b|then\b)[\w'-]+){0,5}? " + _DID + r"\b"
    r"|\b(?:yesterday|last (?:night|week|month|year|time)|earlier (?:today|on)|this morning|ago|back in|apparently)\b", re.I)
# A direct request later in the sentence ("my screen went dark, turn it up please") outweighs a report before it
_REQUEST_TAIL = re.compile(
    r"(?:^|[,.;:!?\u2026-]\s*|\b(?:so|and|then|please|just|now|can you|could you|would you|will you)\s+)(?:please |just |go ahead and |can you |could you |would you )*"
    r"(?:open|close|quit|turn|set|start|stop|play|pause|skip|mute|unmute|lock|take|grab|send|text|email|message|add|put|remind|wake|note|jot|write|dim|lower|raise|"
    r"bring|crank|make|switch|shut|restart|reboot|kill|launch|pull|give|tell|stick|save|capture|screenshot|hold|get|drop|let)\b", re.I)


def cue(text: str):
    """Why the wording suggests this isn't a request ("negated", "retracted",
    "undecided", "question", "reported"), or None."""
    t = _WAKE.sub("", (text or "").strip().replace("\u2019", "'")).strip()
    if not t:
        return None
    if _RETRACTED.search(" " + t):
        return "retracted"
    if is_not_a_request(t) and not _NOT_NEGATION.search(t):
        return "negated"
    if _NEGATED.search(_NOT_NEGATION.sub(" ", t)):
        return "negated"
    if _UNDECIDED.search(t):
        return "undecided"
    if _EXPLAIN.search(t) and not re.match(r"why (?:don'?t|won'?t) you\b", t, re.I):
        return "question"
    if _REPORTED.search(t) and not _REQUEST_TAIL.search(t):
        return "reported"
    return None


def decide(text: str, feature: str, says_now=None) -> str:
    """"act", "ask" or "none" for a feature some router picked for this text.
    says_now: an LLM router's own judgement that it is being asked for now
    (True / False), or None if the router doesn't give one."""
    risk = risk_of(feature)
    if risk == LOW or feature in QUESTION_FEATURES:
        return "act"
    objections = (cue(text) is not None) + (says_now is False)
    signals = 1 if says_now is None else 2
    if objections == signals:
        return "none"
    if objections or at_least(risk, HIGH):
        return "ask"
    return "act"
