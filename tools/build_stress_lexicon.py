"""Build the phonetic stress lexicon from the Open Scriptures Hebrew Bible.

The Westminster Leningrad Codex (morphhb ``wlc/*.xml``) carries cantillation
accents (te'amim), which mark the stressed syllable. For each word we:

1. transliterate it as-is — the te'am fixes the *true* stress;
2. transliterate it again with the te'amim removed — now the rule-based
   fallback (segolate / furtive / ultima) makes its *guess*;
3. if the guess differs from the truth, record a correction keyed on the word.

Only the corrections are stored, so the bundled file stays small and is, by
construction, exactly the set of words the rules get wrong. Two keys are kept:
``pointed`` (vowels, no accents — for pointed input without cantillation) and
``skeleton`` (consonants only — a most-frequent guess for unpointed input).

Stress is stored as a position counted from the end of the word
(1 = ultima, 2 = penult, …), which stays meaningful even when the runtime
syllable count differs slightly from the build-time one.

Usage:
    python tools/build_stress_lexicon.py /path/to/morphhb/wlc \
        biblical_transliteration/data/stress_lexicon.json

Source: Open Scriptures Hebrew Bible (morphhb), CC BY 4.0.
"""
from __future__ import annotations

import functools
import glob
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict

# Allow running from a source checkout without installing.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from biblical_transliteration import hebrew as _hebrew  # noqa: E402
from biblical_transliteration.hebrew import HebrewTransliterator, transliterate_phonetic  # noqa: E402

# The build measures what the RULES ALONE get wrong, so the runtime lexicon
# must be disabled while building — otherwise a previously bundled lexicon
# feeds its own answers into the "guess" and the corrections it supplied
# silently drop out of the rebuilt file (circular contamination).
_hebrew._stress_lexicon = lambda: ({}, {})

TAAM_LO, TAAM_HI = "֑", "֯"      # te'amim / cantillation block
CONS_LO, CONS_HI = "א", "ת"      # Hebrew consonant block
METEG = "ֽ"
MAQAF = "־"
WORD_RE = re.compile(r'<w\b[^>]*>(.*?)</w>(\s*<seg type="x-maqqef">)?', re.S)
TAG_RE = re.compile(r"<[^>]+>")

# The disjunctive accents that sit on the stress and do not put a word in pause: zaqef, zaqef gadol, tipeha, revia,
# tevir, geresh, gershayim, pazer. A conjunctive can draw the stress back before a stressed word (מָ֥לַךְ עַל), and
# etnahta and silluq bring pausal stress, so these words give a word's own stress best.
OWN_STRESS_ACCENTS = frozenset("֖֛֔֕֗֜֞֡")
# Words that the Codex accents only with a positional accent, so that nothing marks their stress, and whose stress the
# rules miss. Each is decided by its grammar.
STRESS = {
    # hollow and geminate verbs, and imperatives and infinitives built on them
    "שָׁטוּ": 2, "שַׁתּוּ": 2, "בָּאָה": 2, "וַיָּחָן": 2, "תֵּתַע": 2, "קַלֹּתִי": 2, "תֹּאמֵרוּ": 2, "וְתָבֹאנָה": 2,
    "הַשְׁקִיפָה": 2, "וְהָקִיצָה": 2, "הוֹצִיאִי": 2, "תַּחֲרִישִׁי": 2,
    # verbs with a suffix or the ending -ti, -ta
    "בָכִיתִי": 2, "עָשָׂנוּ": 2, "קָנָנִי": 2, "הִרְאַנִי": 2, "וּסְקָלוּהָ": 2, "שַׁסֻּהוּ": 2, "הִטַּתּוּ": 2, "נֵאַרְתָּה": 2,
    # nouns, pronouns and names
    "מִשְׁעֶנֶת": 2, "אַתֵּנָה": 2, "לְאֵלֶּה": 2, "פְּתוֹרָה": 2, "פִּלְאֶסֶר": 2,
    "שׁוּבָה": 2, "וּמִחוּצָה": 2, "פִּרְיָמוֹ": 2, "וְשַׁבַּחוּ": 2, "יִקְרָאֻנְנִי": 3,
    # dictionary headwords
    "רְאוּבֵנִי": 1, "כְּנַעַנִי": 1, "בְּהִילוּ": 1, "שׇׂכְלְתָנוּ": 1, "תַּחְתִּי": 1, "מוֹרַשְׁתִּי": 1, "בֶּכֶה": 2, "נֵכַח": 2, "אֶשָּׁה": 1,
    "נָטְפוּ": 1, "יִחַדְּ": 2, "מְעוּנִי": 1, "כּוֹבַע": 2, "אֵפַע": 2, "בְּדֹלַח": 2,
    "בִשְׁכֶם": 1, "נֶגְבָּה": 2, "וְעַמּוּדֵי": 1, "הַמִּדְיָנִי": 1, "וְלַחוֹטֶא": 1, "וְכָתַב": 1, "חָרָה": 1,
}
_ENGINE = HebrewTransliterator()


@functools.lru_cache(maxsize=None)
def stress_is_marked(word: str) -> bool:
    """Do the word's own accents say where its stress is? A positional accent alone does not, nor does a meteg before
    maqaf: counting such a word would feed the engine's guess back to it as evidence."""
    chars = list(unicodedata.normalize("NFC", word))
    first = next((i for i, c in enumerate(chars) if CONS_LO <= c <= CONS_HI), None)
    return first is not None and _ENGINE._stressed_consonant(chars, first) is not None


@functools.lru_cache(maxsize=None)
def phonetic_stress(word: str) -> int | None:
    """The engine's stress for ``word``; most words recur, so each is worked out once."""
    return stress_position(transliterate_phonetic(word))


@functools.lru_cache(maxsize=None)
def strip_teamim(s: str) -> str:
    return "".join(c for c in s if not (TAAM_LO <= c <= TAAM_HI) and c != METEG)


def pointed_key(s: str) -> str:
    """Vowels + dagesh kept, accents, meteg and morpheme '/' removed.

    NFC-normalized: the runtime NFC-normalizes its input before lookup, and
    NFC reorders Hebrew marks (shin/sin dot vs vowel), so source-order keys
    would silently never match. Normalizing here also merges votes for the
    same word written with different mark orders.
    """
    return unicodedata.normalize("NFC", strip_teamim(s).replace("/", ""))


def skeleton_key(s: str) -> str:
    return "".join(c for c in s if CONS_LO <= c <= CONS_HI)


def stress_position(phonetic: str) -> int | None:
    """Position (from the end, 1 = ultima) of the upper-cased syllable."""
    parts = phonetic.strip("-").split("-")
    for i, p in enumerate(parts):
        letters = [c for c in p if c.isalpha()]
        if letters and all(c.isupper() for c in letters):
            return len(parts) - i
    return None


def iter_words(wlc_dir: str):
    for path in sorted(glob.glob(os.path.join(wlc_dir, "*.xml"))):
        data = open(path, encoding="utf-8").read()
        for raw, maqaf in WORD_RE.findall(data):
            txt = TAG_RE.sub("", raw).strip()
            if txt:
                yield txt + (MAQAF if maqaf else "")


def build(wlc_dir: str) -> dict:
    # Tally the stress position per key, from the words whose accents mark it.
    pointed_votes: dict[str, Counter] = defaultdict(Counter)
    own_votes: dict[str, Counter] = defaultdict(Counter)
    skeleton_votes: dict[str, Counter] = defaultdict(Counter)
    seen = used = 0

    for word in iter_words(wlc_dir):
        seen += 1
        if not stress_is_marked(word):
            continue
        truth = phonetic_stress(word)
        if truth is None:
            continue
        used += 1
        pk, sk = pointed_key(word).replace(MAQAF, ""), skeleton_key(word)
        if pk:
            pointed_votes[pk][truth] += 1
            if OWN_STRESS_ACCENTS & set(word):
                own_votes[pk][truth] += 1
        if sk:
            skeleton_votes[sk][truth] += 1

    def mode(counter: Counter) -> int:
        return counter.most_common(1)[0][0]

    # `pointed`: store a key only when its winning stress disagrees with what the
    # rule fallback would predict — i.e. exactly the words the rules get wrong.
    pointed_out: dict[str, int] = {}
    for pk, votes in pointed_votes.items():
        truth = mode(own_votes.get(pk, votes))
        guess = phonetic_stress(pk)
        vowels = "".join(c for c in pk if c in _hebrew.FULL_VOWELS)
        if vowels == "\u05B8\u05B7" and len(skeleton_key(pk)) == 3:
            continue     # qāṭal has final stress; where it does not, the next word drew it back (פָּ֖עַל אֵֽל)
        if guess is not None and truth != guess:
            pointed_out[pk] = truth
    for word, position in STRESS.items():
        pointed_out[pointed_key(word)] = position

    # `skeleton`: a best-effort guess for unpointed input. Unpointed rules always
    # yield ultima, so we keep non-ultima skeletons that win by a clear majority.
    skeleton_out: dict[str, int] = {}
    for sk, votes in skeleton_votes.items():
        total = sum(votes.values())
        win_pos, win_n = votes.most_common(1)[0]
        if win_pos != 1 and total >= 3 and win_n / total >= 0.75:
            skeleton_out[sk] = win_pos

    return {
        "_meta": {
            "source": "Open Scriptures Hebrew Bible (morphhb) WLC, CC BY 4.0",
            "words_seen": seen,
            "words_used": used,
            "pointed_corrections": len(pointed_out),
            "skeleton_entries": len(skeleton_out),
        },
        "pointed": pointed_out,
        "skeleton": skeleton_out,
    }


def main() -> None:
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    wlc_dir, out_path = sys.argv[1], sys.argv[2]
    table = build(wlc_dir)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(table, fh, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(f"wrote {out_path}: {table['_meta']}")


if __name__ == "__main__":
    main()
