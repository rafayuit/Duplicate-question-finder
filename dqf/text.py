"""Shared text normalisation helpers (no NLP libraries, only `re`)."""
import re

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:'[a-z]+)?")
_SPACE_RE = re.compile(r"\s+")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9 ]+")

# Small hand-written stop-word list (kept short on purpose so that words such as
# "how", "why", "not" that change a question's meaning are kept).
STOPWORDS = frozenset(
    """a an the is are was were be been being am do does did of to in on at for
    from by with and or i me my we our you your it its this that these those
    there their they them he she his her can could should would will shall
    may might must has have had as into about so than then just also any some
    get got""".split()
)


def normalize(text):
    """Lower-case, replace punctuation with spaces and collapse whitespace."""
    if text is None:
        return ""
    text = str(text).lower().replace("’", "'")
    text = _NON_ALNUM_RE.sub(" ", text.replace("'", ""))
    return _SPACE_RE.sub(" ", text).strip()


def stem(word):
    """Very small suffix stripper so 'passwords'/'password' and
    'resetting'/'reset' share a term. Deliberately conservative."""
    if word.endswith("ss") or word.isdigit():
        return word
    for suffix in ("ing", "ed", "s"):
        base = word[: -len(suffix)]
        if word.endswith(suffix) and len(base) >= 3:
            if suffix != "s" and base[-1] == base[-2] and base[-1] not in "lsz":
                base = base[:-1]  # resetting -> resett -> reset
            return base
    return word


def word_terms(text):
    """Tokens used by TF-IDF: normalised, stop-words removed, stemmed."""
    return [stem(t) for t in normalize(text).split() if t not in STOPWORDS]


def char_trigram_list(text):
    """All trigrams with repeats (used as TF-IDF terms in 'char' mode)."""
    norm = normalize(text)
    if not norm:
        return []
    padded = " " + norm + " "
    return [padded[i : i + 3] for i in range(len(padded) - 2)]


def char_trigrams(text):
    """Set of three-character sequences of the normalised text.

    Each word is padded with one space on both sides ("  " boundaries are
    collapsed) so 'reset my' gives ' re', 'res', 'ese', 'set', 'et ', ' my', 'my '.
    Words shorter than 3 characters still produce boundary trigrams.
    """
    norm = normalize(text)
    if not norm:
        return set()
    padded = " " + norm + " "
    return {padded[i : i + 3] for i in range(len(padded) - 2)}
