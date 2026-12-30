"""Spoken answers: what the speaker says (fences, tokens, URLs, hashes and paths out), sentence
splitting and the word cap. Pure helpers: no model is involved and nothing here acts on the
fleet."""

from __future__ import annotations

import re

from agentctl_core.kernel import redact

VOICE_WORDS = 60
READ_WORDS = 200
MORE = "More on screen."
AN_AGENT = "an agent"


_FENCE = re.compile(r"```[^\n]*\n.*?(?:```|\Z)", re.S)
_INLINE_FENCE = re.compile(r"```.*?(?:```|\Z)", re.S)
_TAG = re.compile(r"\[\[[^\]\n]*\]\]")
_URL = re.compile(r"\b(?:https?|ftp)://[^\s<>\"']+")
_UUID = re.compile(
    r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"
)
_SID = re.compile(r"(?<![\w@:/.#-])[0-9a-fA-F]{6}(?![\w/-])")
# a whole word with a digit in it: "feedback" and "defaced" are words
_HEX = re.compile(r"(?<!\w)(?=[A-Fa-f]*\d)[0-9A-Fa-f]{7,64}(?!\w)")
_SEG = r"\.?[\w-]+(?:\.[\w-]+)*"
_PATH = re.compile(
    rf"(?<![\w/.-])(?:(?:~|\.{{1,2}})/|/)(?:{_SEG}/)*{_SEG}/?"
    rf"|(?<![\w/.-])(?:{_SEG}/)+{_SEG}/?"
)
_LIST = re.compile(r"^\s*(?:[-*+]\s+|\d+[.)]\s+)(.*)$")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.*?)\s*#*\s*$")


def _drop_url(m) -> str:
    raw = m.group(0)
    trailing = ""
    while raw and raw[-1] in ".,;:!?)]":
        trailing = raw[-1] + trailing
        raw = raw[:-1]
    return trailing if raw else " "


def _paths_to_basename(m) -> str:
    raw = m.group(0).rstrip("/")
    if not raw:
        return " "
    if re.fullmatch(r"[\d/]+", raw):
        return raw  # "3/4" and dates are no paths
    base = raw.split("/")[-1]
    return base or " "


def _markdown_plain(text: str) -> str:
    lines = []
    for line in str(text or "").splitlines():
        m = _LIST.match(line)
        if m:
            item = m.group(1).strip()
            if item and not re.search(r"[.!?…]$", item):
                item += "."
            line = item
        else:
            h = _HEADING.match(line)
            if h:
                line = h.group(1).strip()
            else:
                line = line.strip()
        lines.append(line)
    s = " ".join(ln for ln in lines if ln)
    # bold and italic markers, leaving snake_case identifiers alone
    s = re.sub(r"\*\*(.+?)\*\*", r"\1", s)
    s = re.sub(r"__(.+?)__", r"\1", s)
    s = re.sub(r"(?<!\w)\*([^*\n]+)\*(?!\w)", r"\1", s)
    s = re.sub(r"(?<![\w])_([^_\n]+)_(?![\w])", r"\1", s)
    s = re.sub(r"\*\*+", "", s)
    # inline code markers and table pipes
    s = re.sub(r"`+", "", s)
    s = s.replace("|", " ")
    return s


def speakable(text: str, names: dict[str, str]) -> str:
    """A plain, speakable form of an answer: redacted first, tokens and markup gone, paths as
    basenames. `names`: what agents are called, by short id."""
    s = redact.text(str(text or ""))
    # fenced blocks (including fleet-ui) become one short phrase
    s = _FENCE.sub(" a code block, see the screen ", s)
    s = _INLINE_FENCE.sub(" a code block, see the screen ", s)
    # chip tokens dropped; agent/job/app tokens become names
    s = _TAG.sub(" ", s)

    def agent_repl(m):
        sid = m.group(1)
        return str(names.get(sid) or AN_AGENT)

    s = re.sub(r"@agent:([0-9a-fA-F]{4,12})", agent_repl, s)

    def bare_sid_repl(m):
        # a bare 6-hex agent id is never read out: its name when known, dropped when it mixes
        # letters and digits; all-digit numbers (job ids) and all-letter words
        # ("beaded") stay
        tok = m.group(0)
        name = names.get(tok) or names.get(tok.lower())
        if name:
            return str(name)
        if re.search(r"\d", tok) and re.search(r"[a-fA-F]", tok):
            return " "
        return tok

    s = _SID.sub(bare_sid_repl, s)

    def group_repl(m):
        return (m.group(1) or m.group(2) or "a group").strip() or "a group"

    s = re.sub(r'@group:"([^"\n]+)"|@group:([^\s,.;:!?()\[\]{}]+)', group_repl, s)
    s = re.sub(r"@job:[^\s,.;:!?()\[\]{}]+", "a job", s)
    s = re.sub(r"@app:[^\s,.;:!?()\[\]{}]+", "an application", s)
    # URLs, UUIDs and hex runs (commit hashes etc.) are dropped
    s = _URL.sub(_drop_url, s)
    s = _UUID.sub(" ", s)
    s = _HEX.sub(" ", s)
    # paths become their basename
    s = _PATH.sub(_paths_to_basename, s)
    # markdown
    s = _markdown_plain(s)
    # spaces and empty brackets
    s = re.sub(r"\s+", " ", s)
    s = re.sub(r"\(\s*\)|\[\s*\]|\{\s*\}", "", s)
    s = re.sub(r"\(\s+", "(", s)
    s = re.sub(r"\s+\)", ")", s)
    s = re.sub(r"\s+([.,;:!?])", r"\1", s)
    s = re.sub(r"[,;:]+([.!?])", r"\1", s)  # ": ." after a dropped token
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _break_long(s: str, limit: int = 400) -> list[str]:
    if len(s) <= limit:
        return [s]
    out: list[str] = []
    rest = s.strip()
    while len(rest) > limit:
        cut = -1
        for pat in (r";", r",", r"\s"):
            hits = [m.start() for m in re.finditer(pat, rest[:limit]) if m.start() > 0]
            if hits:
                cut = max(hits)
                break
        if cut <= 0:
            cut = limit
        if rest[cut] in ";,":
            piece, rest = rest[: cut + 1].strip(), rest[cut + 1 :].strip()
        else:
            piece, rest = rest[:cut].strip(), rest[cut + 1 :].strip()
        if piece:
            out.append(piece)
    if rest:
        out.append(rest)
    return out


def sentences(text: str) -> list[str]:
    """Split on . ! ? followed by space/end, keeping decimals and dotted abbreviations ("2.5",
    "i.e.", "v0.9")."""
    s = re.sub(r"\s+", " ", str(text or "")).strip()
    if not s:
        return []
    s = re.sub(r"(?<=\d)\.(?=\d)", "\ue000", s)
    s = re.sub(r"\b(?:[A-Za-z]\.){2,}", lambda m: m.group(0).replace(".", "\ue001"), s)
    parts = re.split(r"(?<=[.!?])(?:\s+|$)", s)
    out: list[str] = []
    for p in parts:
        p = p.replace("\ue000", ".").replace("\ue001", ".").strip()
        if not p:
            continue
        out.extend(_break_long(p, 400))
    return out


def _word_count(s: str) -> int:
    return len(str(s or "").split())


def cap(sents: list[str], words: int) -> tuple[list[str], bool]:
    """Whole sentences up to the word cap; a too-long first sentence is cut at a word plus an
    ellipsis."""
    sents = [str(x).strip() for x in sents or [] if str(x).strip()]
    if not sents:
        return [], False
    kept: list[str] = []
    total = 0
    cut = False
    for i, s in enumerate(sents):
        n = _word_count(s)
        if total + n <= words:
            kept.append(s)
            total += n
            continue
        if i == 0:
            ws = s.split()
            kept.append(" ".join(ws[:words]) + "…")
            total = min(words, len(ws))
        cut = True
        break
    if cut:
        kept.append(MORE)
        return kept, True
    return kept, False


def speech(answer: str, names: dict[str, str], voice: bool) -> dict:
    """The spoken form of an answer: speakable sentences capped for voice or read-aloud."""
    plain = speakable(answer, names)
    capped, more = cap(sentences(plain), VOICE_WORDS if voice else READ_WORDS)
    return {
        "sentences": capped,
        "words": sum(_word_count(s) for s in capped),
        "more": more,
    }
