"""Build the qamats lexicon from the Open Scriptures Hebrew Bible.

The Leningrad Codex writes qamats gadol (ā) and qamats qatan (o) with one sign, so in an unstressed syllable that may
be closed the pointing does not say which it is: חָכְמָה "wisdom" is ḥoḵmāh, אָכְלָה "she ate" is ʾāḵǝlāh. The
grammar does. For each such word morphhb gives the morphology and the Strong's number, and ``short`` decides:

- a prefix (article, preposition, conjunction): gadol;
- a verb: gadol in the perfect, the participle and the D stems, qatan in the hophal, and in the qal imperative and
  infinitive, whose o-vowel it shortens (מָלְכוֹ molḵô), and the qal imperfect before -ḵā (אֶעֱזָבְךָ);
- a noun: qatan when its lemma has holam or a written qamats qatan there (קֹדֶשׁ, קָדְשׁוֹ), gadol when its lemma has another vowel there
  (יָד, יָדְךָ; אֶרֶץ, אָרְצָה), and otherwise what the engine's rule says.

Only the words the engine's rule gets wrong are stored. A word with two readings gets the more frequent one; in
accented text its meteg or accent tells them apart before the lexicon is asked.

Usage:
    python tools/build_qamats_lexicon.py /path/to/morphhb/wlc /path/to/strongs-hebrew-dictionary.js \
        biblical_transliteration/data/qamats_lexicon.json

Sources: Open Scriptures Hebrew Bible (morphhb), CC BY 4.0; Strong's Hebrew dictionary, public domain.
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys
import unicodedata
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from biblical_transliteration import hebrew as _hebrew  # noqa: E402
from biblical_transliteration.hebrew import (  # noqa: E402
    DAGESH, FINAL_FORMS, FULL_VOWELS, HATAF_QAMATS, MAQAF, METEG, QAMATS, HebrewTransliterator,
)

W_RE = re.compile(r'<w ([^>]*)>(.*?)</w>(\s*<seg type="x-maqqef">)?', re.S)
TAG_RE = re.compile(r"<[^>]+>")
HOLAM = "ֹ"
QAMATS_QATAN = "ׇ"   # the Strong's dictionary writes it, unlike the Codex
D_STEMS = set("pPmMkKrDtz")      # piel, polel, pilpel ... and hithpael: compensatory ā before a shewa
O_STEMS = set("H")               # hophal
PASSIVE_D = set("PMKQ")          # pual, polal, pulal, qal passive: qatan before a doubled consonant

# Words whose spelling and morphology above do not settle: each consonant index has a qamats qatan, an empty list means
# that none does. Decided by the word's grammar, as the dictionaries give it.
QATAN = {
    # qutl nouns whose helping vowel is an o too: šōreš, pōʿal, ʾōhel, qōṭeḇ, qōḇel
    "שָׁרָשָׁיו": [0], "מִשָּׁרָשָׁיו": [1], "שָׁרָשֶׁיהָ": [0], "פָּעָלְךָ": [0, 1], "וּפָעָלְךָ": [1, 2], "וּפָעָלְכֶם": [1, 2],
    "בְאָהָלְךָ": [1, 2], "קָטָבְךָ": [0, 1], "קָבָלּוֹ": [0, 1], "קָדָשַׁי": [0], "תָּאֳמֵי": [0], "אָפְסָיִם": [0],
    "בְּאָרְבָּם": [1], "לְחָגָּא": [1], "אָשְׁיוֹתֶיהָ": [0], "אָמָּן": [0], "עָמְדִי": [0], "עָמְדֶךָ": [0],
    "אָנִיָּה": [0], "מֵאָנִיּוֹתֵיהֶם": [1], "כְּדָרְ": [1], "יָהְדָּי": [0],
    # o-imperfects, imperatives and infinitives
    "תְּחָגֻּהוּ": [1], "יֶהְדָּפֶנּוּ": [2], "יִגָּפֶנּוּ": [1], "תְחָנֵּם": [1], "יְחָנֵּנוּ": [1], "שֶׁיְּחָנֵּנוּ": [2],
    "וִיחָנֵנוּ": [2], "יְשָׁדֵּם": [1], "יְשָׁדְדֵם": [1], "יְשָׁלּוּךָ": [1], "יְבָזּוּם": [1], "יַעַצָרְכָה": [2],
    "אֶבְחָנְךָ": [2], "אֶחֱשָׂךְ": [2], "יַחֲשָׁב": [2], "אֶכְרָת": [2], "אֶכְתָּב": [2], "כִּקְסָם": [2], "גְּדָל": [1],
    "מִיָּרְדִי": [1], "רָדְפִי": [0], "מְלָשְׁנִי": [1], "בָּהְשַׁמָּה": [0], "יְתָאֲרֵהוּ": [1], "עָזְבָה": [0],
    # joined by maqaf: rōḇ "abundance", ʿōz "strength"
    "הַבְּרָב־": [2], "עָז־": [0], "קָטָנִּי": [0, 1],
    # none
    "אִיעָצְךָ": [], "אֶשָׁקְךָ": [], "יִירָשְׁךָ": [], "וְנָבְלָה": [], "וַיֶּחָלְקֵם": [], "יִמָּס": [], "בָּתֵּימוֹ": [],
    "בָּשְׂמַת": [], "בָשְׂמַת": [], "וּבָשְׂמַת": [], "מִדָּלְיָו": [], "הַצָּרְעָתִי": [],
    "כַּדָּרְבֹנוֹת": [], "כְּנָוָתְהוֹן": [], "וּכְנָוָתְהוֹן": [], "שְׁמָהָתְהֹם": [],
}
# Words with a vocal shewa inside them that the rules would close.
VOCAL = [
    # "she" verbs and a participle that the Codex has only with their stress drawn back
    "קָפְצָה", "עָמְלָה", "שָׂבְעָה", "יָרְעָה", "זָרְקָה", "שָׁמְרָה", "אָזְלַת", "וְסָפְרָה", "הִשָּׁמְרִי", "מֹשְׁלָה",
    # a long u or i written short: lûlāʾôṯ "loops", gānûḇ "stolen", pînǝḥās
    "לֻלְאֹת", "גְּנֻבְתִי", "וּגְנֻבְתִי", "וּפִנְחָס",
    "צָרְתַנָה",     # to ṣārǝṯān (צָֽרְתָן, Josh 3:16)
]
A_VOWELS = set("ֲֵֶַָ")   # patach, qamats, segol, hataf patach, tsere

# Strong's cites these nouns in a form without the o of their stem.
LEMMAS = {8328: "שֹׁרֶשׁ", 5235: "נֹכֶר", 5672: "עֹבִי", 695: "אֹרֶב", 696: "אֹרֶב", 5977: "עֹמֶד"}

engine = HebrewTransliterator()


def lemmas(path: str) -> dict:
    text = open(path, encoding="utf-8").read()
    table = json.loads(text[text.index("{"):text.rindex("}") + 1])
    return {int(k[1:]): unicodedata.normalize("NFC", LEMMAS.get(int(k[1:]), v["lemma"]))
            for k, v in table.items() if v.get("lemma")}


def letters(text: str) -> list:
    """[(letter, marks)] with final forms folded."""
    out: list = []
    for ch in text:
        if engine._is_hebrew(ch):
            out.append((FINAL_FORMS.get(ch, ch), []))
        elif out and engine._is_combining_mark(ch):
            out[-1][1].append(ch)
    return out


def lemma_vowel(lemma: str, stem: list, at: int):
    """The lemma's vowel on the root letter that is ``stem[at]``: 'o', 'a', or None when it does not say."""
    word = letters(lemma)
    if at >= len(word) or [c for c, _ in word[:at + 1]] != [c for c, _ in stem[:at + 1]]:
        return None
    marks = word[at][1]
    if HOLAM in marks or (at + 1 < len(word) and word[at + 1][0] == "ו" and HOLAM in word[at + 1][1]
                          and not FULL_VOWELS & set(marks)):
        return "o"
    if at + 1 < len(word) and HATAF_QAMATS in stem[at + 1][1] and QAMATS in marks:
        return "a"               # בָּמָה, בָּמֳתֵי
    if QAMATS_QATAN in marks or HATAF_QAMATS in marks:   # חָכְמָה; עֳנִי, whose suffixed form is עָנְיִי
        return "o"
    return "a" if A_VOWELS & set(marks) else None


def short(morph: str, segment: int, main: int, stem: list, at: int, lemma: str, doubled: bool,
          harmony: bool):
    """'o' or 'a' by the grammar, None to leave it to the engine's rule."""
    parts = morph[1:].split("/")
    if segment < main:
        # Before a hataf qamats the article is hā-, but a bare preposition takes the hataf's vowel: בָּאֳנִיּוֹת
        # boʾŏniyyôṯ "in ships", bāʾŏniyyôṯ "in the ships".
        return "o" if harmony and parts[segment] == "R" else "a"
    if "Sd" in parts[main + 1:] and not doubled:
        found = lemma_vowel(lemma, stem, at)
        return "c" if found == "a" else found       # the ending -â: אָרְצָה
    if segment > main:
        return None
    code = parts[main]
    if code.startswith("V"):
        stem_code, form = code[1], code[2:3]
        if morph[0] == "A":      # Aramaic
            if stem_code == "q" and form in "pqrs":
                return "a"
            return "o" if stem_code in "HuU" and at == 0 else None
        if stem_code in PASSIVE_D:
            return "o"
        if stem_code in O_STEMS:
            return "o" if at == 0 else None
        if doubled:
            return "o" if stem_code in PASSIVE_D or form in "vca" else "a"
        if stem_code == "q":
            if form in "vc":
                return "o"
            if form in "pq":     # yāḵōl and qāṭōn keep their o: וְיָכָלְתָּ
                return lemma_vowel(lemma, stem, at) or "a"
            if form in "rsa":
                return "a"
            if form in "iwjh" and at == len(stem) - 3 and stem[-1][0] == "כ" and stem[at][0] != "א":
                return "o"       # before the suffix "you": אֶעֱזָבְךָ
            return None
        if stem_code in D_STEMS or stem_code == "N":
            return "a"
        return None
    return lemma_vowel(lemma, stem, at) if lemma else None


def short_before_maqaf(morph: str, main: int, stem: list, at: int, lemma: str) -> bool:
    """Is the closed final qamats of a word joined by maqaf short: in a verb form with an o-vowel (אֱמָר־), or a noun
    whose lemma has holam there (חָק־)?"""
    code = morph[1:].split("/")[main]
    if code.startswith("V"):
        return code[1] in "qN" and code[2:3] in "vciwjh"
    return lemma_vowel(lemma, stem, at) == "o"


def words(wlc_dir: str):
    for path in sorted(glob.glob(os.path.join(wlc_dir, "*.xml"))):
        for attrs, body, maqaf in W_RE.findall(open(path, encoding="utf-8").read()):
            text = TAG_RE.sub("", body).strip()
            morph = re.search(r'morph="([^"]*)"', attrs)
            lemma = re.search(r'lemma="([^"]*)"', attrs)
            if QAMATS in text and morph and lemma:
                yield text + (MAQAF if maqaf else ""), morph.group(1), lemma.group(1)


def build(wlc_dir: str, strongs_path: str) -> dict:
    strongs = lemmas(strongs_path)
    _hebrew._qamats_lexicon = lambda: {}     # measure what the rule alone gets wrong
    votes: dict = defaultdict(Counter)
    guesses: dict = {}
    for text, morph, lemma in words(wlc_dir):
        text = unicodedata.normalize("NFC", text)
        chars = list(text)
        word, _ = engine._word_consonants(chars, next(i for i, c in enumerate(chars) if engine._is_hebrew(c)))
        candidates = [k for k in range(len(word)) if engine._is_qamats_candidate(word, k)]
        joined = text.endswith(MAQAF) or not any("\u0591" <= c <= "\u05AF" or c == METEG for c in text)
        final = (joined and len(word) > 1 and QAMATS in word[-2][1] and METEG not in word[-2][1]
                 and not FULL_VOWELS & set(word[-1][1]) and chars[word[-1][0]] not in "אהו")
        if not candidates and not final:
            continue
        codes = lemma.split("/")
        numbers = [i for i, c in enumerate(codes) if re.match(r"\d", c.strip())]
        if not numbers:
            continue
        main = numbers[0]
        number = int(re.match(r"\d+", codes[main].strip()).group())
        segment_of, segment = [], 0
        starts = [0]
        for i, c in enumerate(chars):
            if c == "/":
                segment += 1
                starts.append(len(segment_of))
            elif engine._is_hebrew(c):
                segment_of.append(segment)
        first = segment_of.index(main) if main in segment_of else 0
        stem = [(FINAL_FORMS.get(chars[k], chars[k]), m) for k, m in word[first:]]
        plain = "".join(c for c in engine._strip_teamim(text) if c not in "/" + MAQAF)
        key = unicodedata.normalize("NFC", plain)
        if final and len(word) - 2 >= first and segment_of[-2] == main:
            is_short = short_before_maqaf(morph, main, stem, len(word) - 2 - first, strongs.get(number, ""))
            guesses[key + MAQAF] = "a"
            votes[key + MAQAF]["o" if is_short else "a"] += 1
        if not candidates:
            continue
        plain_chars = list(key)
        pword, _ = engine._word_consonants(plain_chars, 0)
        guess, truth = "", ""
        for k in candidates:
            doubled = DAGESH in word[k + 1][1]
            g = "o" if doubled or engine._is_qamats_qatan(plain_chars, pword[k][0]) else "a"
            if HATAF_QAMATS not in word[k + 1][1] and METEG in word[k][1] or engine._stressed_consonant(chars, word[k][0]) == word[k][0]:
                t = None         # the text itself says gadol here; no evidence for the unmarked form
            else:
                t = short(morph, segment_of[k], main, stem, k - first, strongs.get(number, ""), doubled,
                          HATAF_QAMATS in word[k + 1][1]) or g
            # The engine reads a doubled candidate by whether an accent is there, so either answer needs its entry.
            guess, truth = guess + ("*" if doubled else g), truth + (t or "?")
        guesses[key] = guess
        if "?" not in truth:
            votes[key][truth] += 1
    table = {key: c.most_common(1)[0][0] for key, c in votes.items()}
    table = {key: value for key, value in table.items() if value != guesses[key]}
    return {
        "_meta": {
            "source": "Open Scriptures Hebrew Bible (morphhb), CC BY 4.0; built by tools/build_qamats_lexicon.py",
            "words": len(table) + len(QATAN),
        },
        "words": table,
        "vocal": [unicodedata.normalize("NFC", w) for w in VOCAL],
        "qatan": {unicodedata.normalize("NFC", k): v for k, v in QATAN.items()},
    }


def main() -> None:
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    table = build(sys.argv[1], sys.argv[2])
    with open(sys.argv[3], "w", encoding="utf-8", newline="\n") as fh:
        json.dump(table, fh, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print(f"wrote {sys.argv[3]}: {table['_meta']}")


if __name__ == "__main__":
    main()
