"""Hebrew transliteration.

Converts Hebrew text (with or without nikkud) to Latin transliteration in
three schemes:

- ``SBL`` — Society of Biblical Literature academic conventions, with full
  diacritics for begadkefat spirantization (ḇ ḡ ḏ ḵ p̄ ṯ), shewa, qamats,
  and proper distinctions between ḥet/ṭet/ṣade/qof.
- ``SIMPLE`` — reader-friendly approximation retaining ḥ suitable for non-academic use.
- ``PHONETIC`` — modern Hebrew pronunciation hints (e.g. vav as ``v``,
  qof as ``k``).
"""

from enum import Enum
from dataclasses import dataclass
from typing import Optional
import functools
import json
import os
import re
import unicodedata


@functools.lru_cache(maxsize=1)
def _stress_lexicon() -> tuple:
    """Lazily load the OSHB-derived stress lexicon bundled with the package.

    Returns ``(pointed, skeleton)`` dicts mapping a Hebrew key to the stressed
    syllable position counted from the end (1 = ultima, 2 = penult, …). Missing
    or unreadable data degrades gracefully to empty maps (rules-only).

    Keys are NFC-normalized to match runtime lookups (transliterate() NFC-
    normalizes its input, and NFC reorders Hebrew marks — e.g. shin-dot vs
    vowel — so raw source-order keys would never match).
    """
    path = os.path.join(os.path.dirname(__file__), "data", "stress_lexicon.json")
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
        pointed = {
            unicodedata.normalize("NFC", k): v
            for k, v in data.get("pointed", {}).items()
        }
        return pointed, data.get("skeleton", {})
    except (OSError, ValueError):
        return {}, {}


@functools.lru_cache(maxsize=1)
def _qatan_words() -> dict:
    """The words that ``_qamats_lexicon``'s patterns cannot describe: a pointed word to the indexes of its consonants
    whose qamats is qatan, from the "qatan" table of the same file (שָׁרָשָׁיו šorāšāyw is [0])."""
    path = os.path.join(os.path.dirname(__file__), "data", "qamats_lexicon.json")
    try:
        with open(path, encoding="utf-8") as fh:
            return {unicodedata.normalize("NFC", k): v for k, v in json.load(fh).get("qatan", {}).items()}
    except (OSError, ValueError):
        return {}


@functools.lru_cache(maxsize=1)
def _vocal_shewa_words() -> frozenset:
    """Pointed words whose shewa inside the word is vocal though its place says otherwise ("vocal" in the same file)."""
    path = os.path.join(os.path.dirname(__file__), "data", "qamats_lexicon.json")
    try:
        with open(path, encoding="utf-8") as fh:
            return frozenset(unicodedata.normalize("NFC", w) for w in json.load(fh).get("vocal", ()))
    except (OSError, ValueError):
        return frozenset()


@functools.lru_cache(maxsize=1)
def _qamats_lexicon() -> dict:
    """The words whose short or long qamats the pointing alone gets wrong, built by tools/build_qamats_lexicon.py.

    Maps a pointed word (NFC, no accents or meteg) to one letter per qamats that could be short: 'o' for qatan,
    'a' for gadol, 'c' for gadol in a closed syllable (אָרְצָה ʾārṣāh). Missing data degrades to the rules."""
    path = os.path.join(os.path.dirname(__file__), "data", "qamats_lexicon.json")
    try:
        with open(path, encoding="utf-8") as fh:
            words = json.load(fh).get("words", {})
        return {unicodedata.normalize("NFC", k): v for k, v in words.items()}
    except (OSError, ValueError):
        return {}


class TransliterationScheme(Enum):
    """Different transliteration schemes available."""
    SBL = "sbl"           # Society of Biblical Literature (academic)
    SIMPLE = "simple"     # Simplified for general use
    PHONETIC = "phonetic" # Approximate pronunciation


# Unicode ranges for Hebrew
HEBREW_CONSONANTS = {
    # Letter: (SBL, Simple, Phonetic)
    '\u05D0': ('ʾ', '',  ''),       # Aleph א — SBL: ʾ; Simple/Phonetic: dropped
    '\u05D1': ('b', 'b', 'v'),     # Bet ב (without dagesh = v)
    '\u05D2': ('g', 'g', 'g'),     # Gimel ג
    '\u05D3': ('d', 'd', 'd'),     # Dalet ד
    '\u05D4': ('h', 'h', 'h'),     # He ה
    '\u05D5': ('w', 'v', 'v'),     # Vav ו
    '\u05D6': ('z', 'z', 'z'),     # Zayin ז
    '\u05D7': ('ḥ', 'ḥ', 'ḥ'),     # Chet ח → 'ḥ' (dotted h) in EVERY scheme: throaty/pharyngeal 'h', NOT the velar 'kh' of soft Kaf (they merge only in Modern Israeli) and NOT English 'ch'=/tʃ/. The under-dot marks the constricted-throat 'h'.
    '\u05D8': ('ṭ', 't', 't'),     # Tet ט
    '\u05D9': ('y', 'y', 'y'),     # Yod י
    '\u05DA': ('k', 'kh', 'kh'),   # Final Kaf ך
    '\u05DB': ('k', 'k', 'kh'),    # Kaf כ (without dagesh = kh)
    '\u05DC': ('l', 'l', 'l'),     # Lamed ל
    '\u05DD': ('m', 'm', 'm'),     # Final Mem ם
    '\u05DE': ('m', 'm', 'm'),     # Mem מ
    '\u05DF': ('n', 'n', 'n'),     # Final Nun ן
    '\u05E0': ('n', 'n', 'n'),     # Nun נ
    '\u05E1': ('s', 's', 's'),     # Samekh ס
    '\u05E2': ('ʿ', '',  ''),       # Ayin ע — SBL: ʿ; Simple/Phonetic: dropped
    '\u05E3': ('p', 'f', 'f'),     # Final Pe ף
    '\u05E4': ('p', 'p', 'f'),     # Pe פ (without dagesh = f)
    '\u05E5': ('ṣ', 'ts', 'ts'),   # Final Tsade ץ
    '\u05E6': ('ṣ', 'ts', 'ts'),   # Tsade צ
    '\u05E7': ('q', 'q', 'k'),     # Qof ק
    '\u05E8': ('r', 'r', 'r'),     # Resh ר
    '\u05E9': ('ś', 's', 's'),     # Shin ש (default, sin dot changes it)
    '\u05EA': ('t', 't', 't'),     # Tav ת
}

# Vowel points (nikkud)
HEBREW_VOWELS = {
    # Point: (SBL, Simple, Phonetic)
    '\u05B0': ('ǝ', 'e', 'e'),       # Shva — SBL turned-e U+01DD שְׁוָא (vocal shva)
    '\u05B1': ('ĕ', 'e', 'eh'),    # Hataf Segol חֲטַף סֶגּוֹל
    '\u05B2': ('ă', 'a', 'ah'),    # Hataf Patach חֲטַף פַּתָח
    '\u05B3': ('ŏ', 'o', 'oh'),    # Hataf Qamats חֲטַף קָמָץ
    '\u05B4': ('i', 'i', 'ee'),     # Hiriq חִירִיק
    '\u05B5': ('ē', 'e', 'ey'),     # Tsere צֵירֵי (phonetic 'ey' = tsere male; plain tsere → 'e' contextually)
    '\u05B6': ('e', 'e', 'e'),      # Segol סֶגּוֹל (short, like 'bed')
    '\u05B7': ('a', 'a', 'ah'),     # Patach פַּתָח
    '\u05B8': ('ā', 'a', 'ah'),     # Qamats קָמָץ (could be qamats gadol or qatan)
    '\u05B9': ('ō', 'o', 'oh'),     # Holam חוֹלָם
    '\u05BA': ('ō', 'o', 'oh'),     # Holam Haser (for vav)
    '\u05BB': ('u', 'u', 'oo'),     # Qibbuts קִבּוּץ
    '\u05BC': ('', '', ''),        # Dagesh דָּגֵשׁ (handled separately)
    '\u05BD': ('', '', ''),        # Meteg מֶתֶג (stress mark, usually ignored)
    '\u05BE': ('-', '-', '-'),     # Maqaf מַקָּף (hyphen)
    '\u05BF': ('', '', ''),        # Rafe רָפֶה (mark for no dagesh)
    '\u05C1': ('', '', ''),        # Shin dot (handled in shin logic)
    '\u05C2': ('', '', ''),        # Sin dot (handled in shin logic)
    '\u05C3': ('', '', ''),        # Sof Pasuq — verse divider, not phoneme סוֹף פָּסוּק (end of verse)
    '\u05C4': ('', '', ''),        # Upper dot
    '\u05C5': ('', '', ''),        # Lower dot
    '\u05C7': ('o', 'o', 'oh'),     # Qamats Qatan (explicit, modern WLC)
}

# BeGaD KeFaT letters change pronunciation with/without dagesh.
# Per scheme: (with_dagesh, without_dagesh).
# SBL §5.1.1 academic uses macron-under/over for spirants: ḇ ḡ ḏ ḵ p̄ ṯ.
# Simple/Phonetic use the general convention: v g d kh f t.
BEGADKEFAT = {
    # letter:    (SBL,            Simple,        Phonetic)
    '\u05D1': (('b', 'ḇ'),  ('b', 'v'),  ('b', 'v')),   # Bet
    '\u05D2': (('g', 'ḡ'),  ('g', 'g'),  ('g', 'g')),   # Gimel
    '\u05D3': (('d', 'ḏ'),  ('d', 'd'),  ('d', 'd')),   # Dalet
    '\u05DB': (('k', 'ḵ'),  ('k', 'kh'), ('k', 'kh')),  # Kaf
    '\u05E4': (('p', 'p̄'),  ('p', 'f'),  ('p', 'f')),   # Pe (p̄ = p + U+0304)
    '\u05EA': (('t', 'ṯ'),  ('t', 't'),  ('t', 't')),   # Tav
}

# Final letter mappings
FINAL_FORMS = {
    '\u05DA': '\u05DB',  # Final Kaf -> Kaf
    '\u05DD': '\u05DE',  # Final Mem -> Mem
    '\u05DF': '\u05E0',  # Final Nun -> Nun
    '\u05E3': '\u05E4',  # Final Pe -> Pe
    '\u05E5': '\u05E6',  # Final Tsade -> Tsade
}

# Special marks
DAGESH = '\u05BC'

# Letters that the text writes with two vowel points, and how each is read. ``_M`` is any marks on one letter.
_M = '[\u0591-\u05BD\u05BF\u05C1\u05C2\u05C7]*'
_TWO_VOWELS = [(re.compile(pattern), replacement) for pattern, replacement in (
    # A combining grapheme joiner only holds two vowels apart.
    ('\u034F', ''),
    # "To Jerusalem": the yod is read but not written (יְרוּשָׁלְַמָה yǝrûšālaymāh).
    (f'(ל{_M})\u05B0({_M}\u05B7{_M})(?=מ{_M}ה)', '\\1\\2י\u05B0'),
    # A hataf typed as a shewa and a vowel (אָהְָלוֹ ʾohŏlô, Gen 9:21).
    (f'\u05B0({_M})\u05B6', '\u05B1\\1'),
    (f'\u05B0({_M})\u05B7', '\u05B2\\1'),
    (f'\u05B0({_M})\u05B8', '\u05B3\\1'),
    # A word's first vav cannot be doubled, so one with a dagesh is û (וִּקְרָא ûqǝrāʾ, Jonah 3:2).
    ('(?<![\u0591-\u05EA/])ו\u05B4\u05BC', 'ו\u05BC'),
    # The Decalogue writes the vowels of its two readings together (מִתַָּ֑֜חַת, Exod 20:4): the patach is the word's own.
    (f'(\u05B7{_M})\u05B8', '\\1'),
    # A holam on a vav with a vowel of its own belongs to the letter before it (קוָֹי qōwāy, Isa 49:23).
    (f'(?<=[\u05D0-\u05EA])ו({_M}[\u05B4-\u05B8]{_M})\u05B9', '\u05B9ו\\1'),
)]

# Te'amim written on a fixed letter rather than the stressed syllable.
PREPOSITIVE_TEAMIM = frozenset('\u059A\u05A0\u05AD\u059D')   # yetiv, telisha gedolah, dehi, geresh muqdam
POSTPOSITIVE_TEAMIM = frozenset('\u0592\u0599\u05A9\u05AE')  # segolta, pashta, telisha qetanah, zinor
POSITIONAL_TEAMIM = PREPOSITIVE_TEAMIM | POSTPOSITIVE_TEAMIM
METEG = '\u05BD'
MAQAF = '\u05BE'
QAMATS = '\u05B8'
SHEWA = '\u05B0'
HATAF_QAMATS = '\u05B3'
# Vowel points that make a syllable (every one but shewa).
FULL_VOWELS = frozenset('\u05B1\u05B2\u05B3\u05B4\u05B5\u05B6\u05B7\u05B8\u05B9\u05BA\u05BB\u05C7')
HATAFS = frozenset('\u05B1\u05B2\u05B3')
SHIN_DOT = '\u05C1'
SIN_DOT = '\u05C2'


@dataclass
class TransliterationOptions:
    """Configuration options for transliteration."""
    scheme: TransliterationScheme = TransliterationScheme.SBL
    preserve_dagesh_distinction: bool = True  # Distinguish b/v, k/kh, p/f
    mark_shva_na: bool = True                 # Mark vocal shva
    handle_qamats_qatan: bool = True          # Detect qamats qatan (o) vs gadol (a)
    preserve_final_he: bool = True            # Keep final he even when mater lectionis
    # None = default policy: bare consonants (SBL yhwh / Simple yhvh), or the
    # reconstructed "yah-WEH" in Phonetic — never the qere-vowel hybrid. Set a
    # string ("Adonai"/"Hashem"/"YHWH"/"ʾăḏōnāy") to substitute it in every scheme.
    divine_name_substitute: Optional[str] = None


class HebrewTransliterator:
    """
    Main class for Hebrew to Latin transliteration.
    
    Usage:
        # Default — the Tetragrammaton renders as the bare consonants
        # (SBL: yhwh, Simple: yhvh) and, in Phonetic, as the reconstructed
        # "yah-WEH". It is NEVER rendered as the hybrid qere-vowel form (yǝhwāh).
        transliterator = HebrewTransliterator()
        result = transliterator.transliterate("בְּרֵאשִׁית")
        print(result)  # bǝrēʾšîṯ

        # Substitute a reading name for the divine name in every scheme:
        from biblical_transliteration import HebrewOptions
        options = HebrewOptions(divine_name_substitute="Adonai")  # or "Hashem", "YHWH", "ʾăḏōnāy"
        transliterator = HebrewTransliterator(options)
    """
    
    _SCHEME_INDEX_MAP = {
        TransliterationScheme.SBL: 0,
        TransliterationScheme.SIMPLE: 1,
        TransliterationScheme.PHONETIC: 2,
    }

    # Whether the text currently being transliterated carries nikkud; set per
    # call in transliterate(). Pointed default so helpers behave sensibly if
    # ever reached outside transliterate().
    _text_has_nikkud = True

    def __init__(self, options: Optional[TransliterationOptions] = None):
        self.options = options or TransliterationOptions()

    @property
    def _scheme_index(self) -> int:
        return self._SCHEME_INDEX_MAP[self.options.scheme]

    @property
    def scheme(self) -> TransliterationScheme:
        return self.options.scheme

    @scheme.setter
    def scheme(self, value: TransliterationScheme) -> None:
        self.options.scheme = value

    def transliterate(self, hebrew_text: str, scheme: Optional[TransliterationScheme] = None) -> str:
        """
        Transliterate Hebrew text to Latin characters.

        Args:
            hebrew_text: Hebrew string (with or without nikkud)
            scheme: Optional per-call override; falls back to instance scheme.

        Returns:
            Transliterated string
        """
        if scheme is not None:
            saved = self.options.scheme
            self.options.scheme = scheme
            try:
                return self.transliterate(hebrew_text)
            finally:
                self.options.scheme = saved

        hebrew_text = self._one_vowel_per_letter(unicodedata.normalize("NFC", hebrew_text))
        # Unpointed text carries no dagesh information, so begadkefat letters
        # default to their stop values (b g d k p t) rather than spirantizing
        # everywhere — word-initial spirants are the worse guess.
        self._text_has_nikkud = any(
            'ְ' <= c <= 'ּ' or c in ('ׁ', 'ׂ', 'ׇ') for c in hebrew_text
        )
        # Mask the Tetragrammaton with a sentinel BEFORE transliteration so the
        # Masoretic qere vowels never get mechanically rendered into the hybrid
        # "yǝhwāh" form (the classic Jehovah error). The sentinel is non-Hebrew,
        # non-alpha, and non-combining, so it survives the main loop, the
        # phonetic stress-formatter, and post-processing untouched; we swap it
        # for the final rendering as the very last step.
        hebrew_text = self._mask_divine_name(hebrew_text)

        # Per-consonant tracking for Phonetic syllabification + stress.
        # Each entry: (text_emitted, has_taam, has_vowel, is_word_break_after)
        is_phonetic = self.options.scheme == TransliterationScheme.PHONETIC
        units: list = [] if is_phonetic else None

        result = []
        chars = list(hebrew_text)
        i = 0

        while i < len(chars):
            char = chars[i]

            # Skip non-Hebrew characters (pass through). Real word boundaries
            # split syllable runs; morpheme separator "/" is a morphhb
            # annotation, not a word break — te'am still scopes the whole
            # compound. In Phonetic mode the "/" is omitted altogether so the
            # output reads as the word is actually pronounced.
            if not self._is_hebrew(char):
                if char == '־':
                    # Maqaf: word-joining punctuation (not a combining mark) —
                    # render as a hyphen and mark the word break. This is the
                    # single place maqaf is emitted, including after a masked
                    # divine name or a skipped mater.
                    result.append('-')
                    if is_phonetic and units and not units[-1][3]:
                        last = units[-1]
                        units[-1] = (last[0], last[1], last[2], True, last[4])
                elif not self._is_combining_mark(char):
                    internal_slash = (
                        char == '/' and units and not units[-1][3] and i + 1 < len(chars)
                        and (self._is_hebrew(chars[i + 1]) or chars[i + 1] == self._DIVINE_SENTINEL)
                    )
                    if not internal_slash:
                        result.append(char)
                    if units and not units[-1][3] and not internal_slash:
                        last = units[-1]
                        units[-1] = (last[0], last[1], last[2], True, last[4])
                i += 1
                continue

            # Check if this is a mater lectionis (vowel letter to skip), or --
            # in Phonetic -- a diphthong glide yod folded into the preceding
            # vowel digraph (ai / oy), which must not also emit a bare 'y'.
            if (self._is_mater_lectionis(chars, i)
                    or (is_phonetic and self._is_phonetic_diphthong_glide_yod(chars, i))):
                i += 1
                while i < len(chars) and self._is_combining_mark(chars[i]):
                    i += 1
                continue

            # Look ahead for combining marks
            marks = []
            j = i + 1
            while j < len(chars) and self._is_combining_mark(chars[j]):
                marks.append(chars[j])
                j += 1

            transliterated = self._process_character(char, marks, chars, i)
            if not is_phonetic:
                result.append(transliterated)
            else:
                # Only a Hebrew word creates a placeholder for stress formatting.
                if not units or units[-1][3]:
                    result.append(None)
                has_taam = self._stressed_consonant(chars, i) == i
                # Strip the maqaf-as-vowel hyphen from the unit text — it's a
                # word-boundary marker, not part of the syllable.
                unit_text = transliterated.replace('-', '')
                has_vowel = self._unit_has_vowel(unit_text, marks)
                # If maqaf was in this consonant's marks, it ends a word.
                ends_word = '־' in marks
                # Coarse nucleus tag for rule-based stress when no te'am is
                # present: 'furtive' (final-guttural furtive patach → penult,
                # e.g. רוּחַ) or 'segol' (segolate/retracted penult, e.g. מֶלֶךְ,
                # וַיֹּאמֶר). Everything else defaults to ultima.
                if self._is_furtive_patach(char, marks, chars, i):
                    vtag = 'furtive'
                elif SHEWA in marks:
                    vtag = 'shewa'
                elif 'ֶ' in marks:  # segol U+05B6
                    vtag = 'segol'
                elif '\u05B7' in marks:
                    vtag = 'guttural patach' if char in 'אהחע' else 'patach'
                elif '\u05B4' in marks and char == 'י':
                    vtag = 'yod hiriq'
                else:
                    vtag = None
                # Vowel-only emission (vav-with-holam, shuruk) belongs with
                # the previous syllable since it's a postposed mater providing
                # the vowel for the preceding consonant — e.g. ל + ו(holam) =
                # `lo`, not `l` followed by a free-standing `o`.
                # Phonetic v0.2.0 digraphs ("oh", "ee", "oo", "ah", "eh",
                # "ey") emit a vowel sound but contain a non-vowel
                # letter ('h', 'y'), so the strict all-vowel check would
                # reject them and the syllabifier would never merge a
                # vav-holam "oh" with the preceding consonant. Recognize
                # the known digraphs explicitly.
                only_vowel = bool(unit_text) and (
                    all(c.lower() in 'aeiou' for c in unit_text)
                    or unit_text.lower() in {'oh', 'ee', 'oo', 'ah', 'eh', 'ey', 'oy', 'ai'}
                )
                if char == 'ו' and only_vowel and units and not units[-1][3] and not units[-1][2]:
                    prev_text, prev_taam, _, prev_break, prev_vtag = units[-1]
                    units[-1] = (prev_text + unit_text, prev_taam or has_taam, True,
                                 prev_break or ends_word, prev_vtag or vtag)
                elif unit_text.endswith('ahyi'):  # both vowels of יְרוּשָׁלִַם: LAH-yim
                    units.append((unit_text[:-2], has_taam, True, False, 'patach'))
                    units.append(('yi', False, True, ends_word, 'yod hiriq'))
                else:
                    units.append((unit_text, has_taam, has_vowel, ends_word, vtag))

            i = j

        if is_phonetic:
            word_keys = self._hebrew_word_keys(hebrew_text)
            output = self._format_phonetic_with_stress(result, units, word_keys).strip()
        else:
            output = self._post_process(''.join(result))

        # Swap the divine-name sentinel for its final rendering last, so the
        # replacement text is immune to syllabification and stress markup.
        if self._DIVINE_SENTINEL in output:
            output = output.replace(self._DIVINE_SENTINEL, self._render_divine_name())

        return output

    @staticmethod
    def _one_vowel_per_letter(text: str) -> str:
        """The text with a second vowel point on a letter resolved (``_TWO_VOWELS``)."""
        for pattern, replacement in _TWO_VOWELS:
            text = pattern.sub(replacement, text)
        return text

    @staticmethod
    def _unit_has_vowel(text: str, marks: list) -> bool:
        """Did this consonant emit a vowel in its output? Used to decide if a
        following consonant-only emission closes the previous syllable."""
        # In Phonetic, a consonant gets a vowel if the marks include a real
        # vowel point (excluding silent shewa). We approximate by checking the
        # text for any ASCII vowel character.
        return any(c in 'aeiou' for c in text)

    def _is_furtive_patach(self, char: str, marks: list,
                           chars: list = None, index: int = None) -> bool:
        """Patach under a word-final guttural (ח/ע, or ה with mappiq) — the
        furtive patach. Its vowel is an epenthetic glide, so stress falls on
        the preceding syllable (רוּחַ → ROO-akh)."""
        if 'ַ' not in marks:  # patach U+05B7
            return False
        is_guttural = char in ('ח', 'ע') or (char == 'ה' and DAGESH in marks)
        if not is_guttural or chars is None or index is None:
            return False
        for k in range(index + 1, len(chars)):
            if self._is_hebrew(chars[k]):
                return False
            if not self._is_combining_mark(chars[k]):
                break
        return True

    @staticmethod
    def _ending_stress(skeleton: str, vowels: str, closed: bool, doubled: bool, open_end: bool) -> Optional[int]:
        """The stress position from the end (1 or 2) that a word's ending fixes, or None.

        ``skeleton`` is the word's letters; ``vowels`` its full vowels in order, with 'U' and 'O' for the vav vowels
        and 'I' and 'E' for a hiriq or tsere with yod; ``closed``, whether the last syllable but one ends in a
        consonant with shewa; ``doubled``, whether the last syllable's first consonant is doubled; ``open_end``,
        whether the last letter has the last vowel."""
        if len(vowels) < 2:
            return None
        last, before = vowels[-1], vowels[-2]
        segol, qamats, patach = '\u05B6', QAMATS, '\u05B7'
        if last == segol and skeleton[-1] == 'ה':
            return 1                                        # yivnéh, miḵséh
        if last == segol and len(skeleton) > 4 and skeleton[-2:] in ('הם', 'הן', 'כם', 'כן', 'תם', 'תן'):
            return 1                                        # -hém, -ḵém, -tém
        if last == qamats and skeleton[-1] in 'ךה' and before == segol and not closed:
            return 2                                        # -éḵā, -éhā; not dabberḵā
        if len(skeleton) > 4 and (last == 'I' and skeleton[-2:] == 'ני' and before in (patach, '\u05B5', 'U')
                                  or last == 'U' and skeleton[-2:] in ('נו', 'הו')):
            return 2                                        # -anî, -ēnî, -ûnî "me", -nû, -hû; not ʾaḏmōnî, têmānî
        if len(skeleton) == 3 and last == patach and (
                before == '\u05B9' and skeleton[1] in 'אהחע'
                or before == '\u05B5' and skeleton[2] in 'חע' and skeleton[0] not in 'אינת'):
            return 2                                        # póʿal, ṭép̄aḥ; not yēḏáʿ
        if last == 'U' and before in 'IU' and skeleton[-1] == 'ו':
            return 2                                        # hišmîḏû, yāšûḇû
        if last == 'I' and skeleton[-2:] == 'תי' and before == patach:
            return 1 if closed and skeleton[0] == 'ו' else 2  # wǝqāṭaltî́, qāṭáltî
        if last == qamats and skeleton[-1] == 'ת' and open_end:
            if before == patach and closed and skeleton[0] == 'ו':
                return 1                                    # wǝqāṭaltā́
            if before in (patach, 'I') or skeleton[-2:] == 'את':
                return 2                                    # qāṭáltā, sālîṯā, bāʾṯā
        if last == 'U' and skeleton[-1] == 'ו' and (doubled and before in (patach, 'O')
                            or before == '\u05B4' and len(vowels) > 2 and not closed and not doubled):
            return 2                                        # nāmássû, wayyimṣíʾû
        if last == qamats and skeleton[-2:] == 'נה' and closed and before == patach and skeleton.lstrip('ו')[0] == 'ת':
            return 2                                        # tiḵráʿnâ
        return None

    @staticmethod
    def _rule_stress_index(vtags: list) -> int:
        """Best-guess stressed-syllable index when no te'am is available.

        Hebrew default stress is ultima (milra). The common penult (milel)
        exceptions we can detect from the vowel pattern alone:
          - a furtive patach in the final syllable (rúaḥ, gāḇíaʿ);
          - a final segol, the hallmark of segolate nouns (mélek, séfer) and of
            retracted forms like wayyiqtol (wayyómer);
          - the segolates' shapes with a guttural or yod: réqaḥ, šáḥar, báyit.
        Fully unpointed input has no tags here, so it falls through to ultima.
        """
        n = len(vtags)
        if n <= 1:
            return n - 1
        a_vowels = ('patach', 'guttural patach')
        if (vtags[-1] in ('furtive', 'segol')
                or vtags[-2] == 'segol' and vtags[-1] in a_vowels
                or vtags[-2] in a_vowels and vtags[-1] in ('guttural patach', 'yod hiriq')):
            return n - 2  # penult
        return n - 1      # ultima

    @staticmethod
    def _strip_teamim(s: str) -> str:
        """Without te'amim, meteg, and the paseq or sof pasuq after a word, which vary from verse to verse."""
        return ''.join(c for c in s if not ('֑' <= c <= '֯') and c not in (METEG, '\u05C0', '\u05C3'))

    def _word_consonants(self, chars: list, index: int) -> tuple:
        """The word around ``index`` as ``[(position, marks), ...]``, and whether a maqaf ends it.

        A morphhb "/" stays inside the word; maqaf, spaces and anything else end it."""
        inside = lambda ch: self._is_hebrew(ch) or self._is_combining_mark(ch) or ch == '/'
        start, end = index, index + 1
        while start > 0 and inside(chars[start - 1]):
            start -= 1
        while end < len(chars) and inside(chars[end]):
            end += 1
        word: list = []
        for k in range(start, end):
            if self._is_hebrew(chars[k]):
                word.append((k, []))
            elif word and chars[k] != '/':
                word[-1][1].append(chars[k])
        return word, end < len(chars) and chars[end] == MAQAF

    def _stressed_consonant(self, chars: list, index: int) -> Optional[int]:
        """Position of the consonant whose accent marks the stress of the word around ``index``, or None when the
        accents do not say.

        The last te'am on a word marks its stress; an earlier one is secondary (הַכֹּ֣הֲנִ֔ים, רְשָׁ֫עִ֥ים). A
        prepositive or postpositive te'am sits on the first or last letter whatever the stress, unless it is
        written twice, when the other copy marks it (תֹ֙הוּ֙). A word with no te'am and no maqaf after it
        ends its verse: its last meteg is silluq, which marks the stress. A meteg anywhere else is secondary, and so
        is every accent before maqaf, where the next word has the stress (אַ֥שְֽׁרֵי־)."""
        word, before_maqaf = self._word_consonants(chars, index)
        if before_maqaf:
            return None
        teamim = [(k, m) for k, marks in word for m in marks if '\u0591' <= m <= '\u05AF']
        for k, m in teamim:
            if sum(1 for _, other in teamim if other == m) > 1:
                if m in POSTPOSITIVE_TEAMIM:
                    return k
                if m in PREPOSITIVE_TEAMIM:
                    return [kk for kk, other in teamim if other == m][-1]
        # The stress falls on the last or the last but one full syllable, so a mark further back is secondary.
        # A consonant with no point of its own opens the syllable of the vav vowel after it (צָפ֑וֹנָה).
        syllables = []
        for at, (k, marks) in enumerate(word):
            if chars[k] in 'אהחע' and '\u05B7' in marks and at + 1 == len(word):
                continue  # furtive patach
            if (chars[k] in 'אהחע' and 0 < at < len(word) - 1
                    and {'\u05B6', '\u05B7'} & set(marks) & set(word[at - 1][1])
                    and (DAGESH not in word[at + 1][1] or chars[word[at + 1][0]] == 'ו')
                    and any((FULL_VOWELS | {DAGESH}) & set(m) for _, m in word[at + 1:])):
                continue  # a helping vowel, short like a hataf: וַיַּ֣עַשׂוּ, נֶ֣עֶרְמוּ
            if (FULL_VOWELS - HATAFS) & set(marks):
                syllables.append(k)
            elif chars[k] == 'ו' and DAGESH in marks:
                syllables.append(k)
            else:
                continue
            opens = at - 1
            while chars[k] == 'ו' and opens >= 0 and not (FULL_VOWELS | {SHEWA}) & set(word[opens][1]):
                syllables[-1] = word[opens][0]
                if chars[word[opens][0]] != 'א':
                    break
                opens -= 1
        possible = lambda k: sum(1 for other in syllables if other > k) <= 1
        placed = [(k, m) for k, m in teamim if m not in POSITIONAL_TEAMIM and possible(k)]
        if [m for _, m in teamim] == ['\u059A'] and syllables:
            return syllables[0]  # yetiv is only written on a word whose first syllable has the stress
        # Oleh, which joins the accent before it, stands after the stress when the word has both (מִמִּשְׁפַּ֪חַ֫ת).
        placed = [k for k, m in placed if m != '\u05AB'] or [k for k, _ in placed]
        if placed:
            return placed[-1]
        segolate = [m for _, marks in word for m in marks if m in FULL_VOWELS][-2:] == ['\u05B6', '\u05B6']
        if [m for _, m in teamim] == ['\u0599'] and syllables and not segolate:
            return syllables[-1]  # a pashta is written twice unless the last syllable has the stress
        if teamim and syllables and METEG in dict(word)[syllables[-1]]:
            return syllables[-1]  # a meteg on the last syllable is not secondary: ק֭וּמָֽה
        if not teamim:
            silluq = [k for k, marks in word if METEG in marks and possible(k) and SHEWA not in marks and not HATAFS & set(marks)]
            if silluq:
                return silluq[-1]
        return None

    def _hebrew_word_keys(self, text: str) -> list:
        """Split ``text`` into Hebrew words (the same boundaries the phonetic
        formatter uses) and return ``(pointed_key, skeleton_key)`` for each, so
        a per-word stress can be looked up in the OSHB lexicon.

        pointed_key = letters + vowels (te'amim and morpheme '/' removed);
        skeleton_key = consonants only. Maqaf and any non-Hebrew delimiter end a
        word; '/' and combining marks stay within it.
        """
        words: list = []
        cur: list = []

        def flush():
            if any(self._is_hebrew(c) for c in cur):
                w = ''.join(cur)
                pointed = self._strip_teamim(w).replace('/', '')
                skeleton = ''.join(c for c in w if self._is_hebrew(c))
                words.append((pointed, skeleton))
            cur.clear()

        for ch in text:
            if self._is_hebrew(ch):
                cur.append(ch)
            elif ch == '־':      # maqaf — word boundary
                flush()
            elif self._is_combining_mark(ch):
                cur.append(ch)        # vowels / dagesh / te'amim stay with the word
            elif ch == '/':
                cur.append(ch)        # morpheme separator (stripped from the key)
            else:
                flush()               # whitespace, sentinel, punctuation
        flush()
        return words

    @staticmethod
    def _lexicon_stress(keys: tuple) -> Optional[int]:
        """Look up a word's stress position (from the end) in the OSHB lexicon: a pointed word by its points, an
        unpointed one by its consonants. A pointed word that is not listed follows the rules; its consonants alone
        would give it another word's stress (מָלַךְ mālaḵ that of מֶלֶךְ)."""
        if keys is None:
            return None
        pointed, skeleton = _stress_lexicon()
        pk, sk = keys
        if pk and pk in pointed:
            return pointed[pk]
        if sk and sk in skeleton and not FULL_VOWELS & set(pk):
            return skeleton[sk]
        return None

    def _word_ending_stress(self, keys: tuple) -> Optional[int]:
        """``_ending_stress`` of a pointed word, from its lexicon keys."""
        word = [(keys[0][k], marks) for k, marks in self._word_consonants(list(keys[0]), 0)[0]]
        vowels = ''
        for at, (letter, marks) in enumerate(word):
            full = [m for m in marks if m in FULL_VOWELS]
            if letter == 'ו' and '\u05B9' in marks and vowels and not (
                    FULL_VOWELS | {SHEWA}) & set(word[at - 1][1]):
                vowels += 'O'
            elif full:
                male = at + 1 < len(word) and word[at + 1][0] == 'י' and not word[at + 1][1]
                vowels += {'\u05B4': 'I', '\u05B5': 'E'}.get(full[0], full[0]) if male else full[0]
            elif letter == 'ו' and DAGESH in marks:
                vowels += 'U'
        # The consonant that opens the last syllable: the letter before a vowel letter, else the last.
        onset = -2 if len(word) > 1 and (word[-1][0] == 'ו' or not word[-1][1]) else -1
        return self._ending_stress(keys[1], vowels, len(word) > 2 and SHEWA in word[onset - 1][1],
                                   len(word) > 1 and DAGESH in word[onset][1], bool(FULL_VOWELS & set(word[-1][1])))

    def _format_phonetic_with_stress(self, output: list, units: list,
                                     word_keys: Optional[list] = None) -> str:
        """Hyphenate Phonetic output and capitalize the te'am-bearing syllable.

        Algorithm:
            1. Group consonant-emission units into words (split on the
               is_word_break flag).
            2. Within each word, merge consonant-only units into the previous
               syllable so closed syllables stay intact (mishpat → mish-PAT,
               not mish-pa-t).
            3. The unit carrying the te'am is the stressed syllable. If no
               te'am is found (unpointed text), default to ultima.
            4. Reconstruct each word: hyphen-join syllables, uppercase the
               stressed one. Splice back into the original output, replacing
               only the consecutive Hebrew-emission span for that word so we
               don't disturb spaces, slashes, or punctuation.
        """
        # Walk units, group into words.
        words: list[list] = [[]]
        for u in units:
            words[-1].append(u)
            if u[3]:
                words.append([])
        if not words[-1]:
            words.pop()

        # The lexicon override is keyed per word; only trust the alignment when
        # the word counts match, otherwise degrade safely to rules-only.
        use_keys = word_keys is not None and len(word_keys) == len(words)

        formatted_words: list[str] = []
        for word_idx, word_units in enumerate(words):
            if not word_units:
                continue
            # Merge consonant-only units into preceding syllable.
            syllables: list[tuple[str, bool, object]] = []  # (text, taam, vtag)
            closed: set = set()  # indexes of the syllables that a consonant closes
            for text, taam, has_vowel, _, vtag in word_units:
                if syllables and not has_vowel:
                    prev_text, prev_taam, prev_vtag = syllables[-1]
                    if text:
                        closed.add(len(syllables) - 1)
                    syllables[-1] = (prev_text + text, prev_taam or taam, prev_vtag)
                else:
                    syllables.append((text, taam, vtag))

            if not syllables:
                continue

            n = len(syllables)
            # A te'am, when present, is authoritative. Otherwise prefer the
            # OSHB lexicon (exact stress for known words), then fall back to the
            # rule heuristic keyed on the syllable nucleus tags.
            stressed = next((idx for idx, (_, t, _) in enumerate(syllables) if t), None)
            if stressed is None:
                pos = self._lexicon_stress(word_keys[word_idx]) if use_keys else None
                if pos is not None:
                    stressed = max(0, min(n - 1, n - pos))
                else:
                    ending = self._word_ending_stress(word_keys[word_idx]) if use_keys else None
                    # Only an open syllable before the last makes a segolate's shape (réqaḥ, not ḥelqáy).
                    stressed = self._rule_stress_index(
                        [None if k in closed and k < n - 1 else v for k, (_, _, v) in enumerate(syllables)])
                    if ending is not None:
                        stressed = max(0, n - ending)
                while stressed < n - 1 and syllables[stressed][2] == 'shewa':
                    stressed += 1  # a shewa is never stressed

            parts = [
                (text.upper() if idx == stressed else text)
                for idx, (text, _, _) in enumerate(syllables)
            ]
            formatted_words.append('-'.join(p for p in parts if p))

        words_iter = iter(formatted_words)
        for i, part in enumerate(output):
            if part is not None:
                continue
            # Collapse h-final vowel + mappiq he only within generated words.
            word = re.sub(r'([hH])\1+', r'\1', next(words_iter))
            if i + 1 < len(output) and output[i + 1] == self._DIVINE_SENTINEL:
                # Fused prefixes are unstressed before the divine name.
                word = word.lower() + '-'
            output[i] = word
        return ''.join(output)

    def _is_hebrew(self, char: str) -> bool:
        """Check if character is a Hebrew letter."""
        return '\u05D0' <= char <= '\u05EA'
    
    def _is_combining_mark(self, char: str) -> bool:
        """Check if character is a Hebrew combining mark (vowel, dagesh, etc.).

        Maqaf (U+05BE) sits inside the points block but is punctuation \u2014 a
        word boundary, not a mark on the preceding consonant. Excluding it
        here makes every word-boundary scan (mater detection, shva rules,
        furtive patach, qamats qatan, divine-name masking) treat it
        correctly; the main loop renders it as a hyphen."""
        if char == '\u05BE':
            return False
        return '\u05B0' <= char <= '\u05C7' or '\u0591' <= char <= '\u05AF'

    def _find_tetragrammaton(self, chars: list) -> list:
        """
        Find all occurrences of the Tetragrammaton (יהוה) in the text.

        Returns list of (start_index, end_index) tuples marking spans to replace.
        Handles vowel points interspersed between consonants.
        """
        TETRA_CONSONANTS = ['\u05D9', '\u05D4', '\u05D5', '\u05D4']  # י ה ו ה

        spans = []
        i = 0

        while i < len(chars):
            # Try to match Tetragrammaton starting at position i
            if chars[i] == TETRA_CONSONANTS[0]:  # Yod
                match_positions = [i]
                tetra_idx = 1
                j = i + 1

                # Walk through chars, skipping combining marks, matching consonants
                while j < len(chars) and tetra_idx < 4:
                    if self._is_combining_mark(chars[j]):
                        j += 1  # Skip vowel points, cantillation, etc.
                    elif chars[j] == TETRA_CONSONANTS[tetra_idx]:
                        match_positions.append(j)
                        tetra_idx += 1
                        j += 1
                    else:
                        break  # Wrong consonant, no match

                if tetra_idx == 4:
                    # Found all four consonants - include trailing marks
                    # (maqaf is not a combining mark, so it survives in output).
                    end = match_positions[-1] + 1
                    while end < len(chars) and self._is_combining_mark(chars[end]):
                        end += 1

                    # YHWH never takes suffixes: a Hebrew letter right after
                    # means this is a longer word, not the divine name.
                    # (Leading letters are NOT checked — prefixed forms like
                    # וַיהוָה / לַיהוָה / בַּיהוָה are real and must mask.)
                    if end < len(chars) and self._is_hebrew(chars[end]):
                        i += 1
                        continue

                    spans.append((i, end))
                    i = end  # Skip past this match
                    continue

            i += 1

        return spans

    # Sentinel marking a masked Tetragrammaton through the pipeline. Private-use
    # codepoint U+E000 (written as an escape so editors cannot mangle it): not Hebrew, not a combining mark, and str.isalpha() is False, so
    # neither the main loop nor the phonetic stress-formatter touch it.
    _DIVINE_SENTINEL = ''

    def _mask_divine_name(self, text: str) -> str:
        """Replace every Tetragrammaton span with the divine-name sentinel.

        Always runs (regardless of options) so the qere-pointed form is never
        transliterated mechanically. The sentinel is resolved to its final
        rendering at the end of :meth:`transliterate`.
        """
        chars = list(text)
        spans = self._find_tetragrammaton(chars)

        if not spans:
            return text

        result = []
        last_end = 0
        for start, end in spans:
            result.append(text[last_end:start])
            result.append(self._DIVINE_SENTINEL)
            last_end = end
        result.append(text[last_end:])

        return ''.join(result)

    def _render_divine_name(self) -> str:
        """The string the Tetragrammaton sentinel resolves to for this scheme.

        - An explicit ``divine_name_substitute`` always wins (e.g. "Adonai",
          "Hashem", "YHWH", "ʾăḏōnāy") — the reverent spoken-qere readings are
          opt-in.
        - Phonetic defaults to the reconstructed pronunciation "yah-WEH"
          (stress on the second syllable), because the bare consonants are
          unpronounceable — the whole point of phonetic — and a consumer that
          wants the reverent "Adonai"/"Hashem" reading asks for it explicitly.
        - SBL/Simple default to the four bare consonants (yhwh / yhvh) via the
          scheme's own consonant map. We deliberately never emit the hybrid
          qere-vowel form (yǝhwāh): that is the Jehovah error.
        """
        if self.options.divine_name_substitute is not None:
            return self.options.divine_name_substitute
        if self.options.scheme == TransliterationScheme.PHONETIC:
            return 'yah-WEH'
        idx = self._scheme_index
        # Yod-He-Vav-He through the scheme's consonant mapping.
        return ''.join(
            HEBREW_CONSONANTS[c][idx]
            for c in ('י', 'ה', 'ו', 'ה')
        )

    def _process_character(self, char: str, marks: list, chars: list = None, index: int = None) -> str:
        """Process a single Hebrew character with its combining marks."""
        
        has_dagesh = DAGESH in marks
        has_shin_dot = SHIN_DOT in marks
        has_sin_dot = SIN_DOT in marks
        
        # Handle Shin/Sin
        if char == '\u05E9':  # Shin
            if has_sin_dot:
                # SBL academic keeps \u015Bin distinct from samek (s); only the
                # ASCII Simple/Phonetic schemes collapse both to plain 's'.
                consonant = '\u015B' if self._scheme_index == 0 else 's'  # Sin
            else:
                consonant = 'š' if self._scheme_index == 0 else 'sh'  # Shin
        
        # Handle BeGaD KeFaT with dagesh. Unpointed text has no dagesh
        # information, so default to the stop value there.
        elif char in BEGADKEFAT and self.options.preserve_dagesh_distinction:
            with_dagesh, without_dagesh = BEGADKEFAT[char][self._scheme_index]
            consonant = with_dagesh if (has_dagesh or not self._text_has_nikkud) else without_dagesh

        # Handle final forms — route through BEGADKEFAT for final kaf/pe so spirants
        # (e.g. ḵ in מֶלֶךְ) are emitted in SBL academic style. Finals keep the
        # spirant default even in unpointed text: word-final position is
        # post-vocalic, so the spirant is the right guess there.
        elif char in FINAL_FORMS:
            base_char = FINAL_FORMS[char]
            if base_char in BEGADKEFAT and self.options.preserve_dagesh_distinction:
                with_dagesh, without_dagesh = BEGADKEFAT[base_char][self._scheme_index]
                consonant = with_dagesh if has_dagesh else without_dagesh
            elif base_char in HEBREW_CONSONANTS:
                consonant = HEBREW_CONSONANTS[base_char][self._scheme_index]
            else:
                consonant = HEBREW_CONSONANTS.get(char, ('?', '?', '?'))[self._scheme_index]
        # Standard consonant
        elif char in HEBREW_CONSONANTS:
            consonant = HEBREW_CONSONANTS[char][self._scheme_index]
        
        else:
            consonant = '?'
        
        # Process vowels. Qere-perpetuum stacking (יְרוּשָׁלִַם / pausal
        # יְרוּשָׁלִָם): when hiriq is written together with patach or qamats
        # under one consonant, the a-vowel is read first (-laim), regardless
        # of mark order in the source.
        vowel_marks = marks
        if 'ִ' in marks and ('ַ' in marks or 'ָ' in marks):
            vowel_marks = sorted(
                marks, key=lambda m: m not in ('ַ', 'ָ')
            )
        vowels = []
        for mark in vowel_marks:
            if mark in HEBREW_VOWELS:
                vowel = HEBREW_VOWELS[mark][self._scheme_index]
                if vowel and mark != DAGESH:  # Don't add dagesh as vowel
                    # Special handling for qamats - distinguish qamats gadol (a) from qamats qatan (o)
                    if mark == '\u05B8' and self.options.handle_qamats_qatan:  # Qamats
                        if self._is_qamats_qatan(chars, index):
                            # Qamats qatan = 'o' (SBL/Simple) per SBLHS; ŏ is
                            # reserved for hataf qamats. Phonetic uses 'oh': the
                            # modern Israeli reflex is the same /o/ as holam, and
                            # bare word-final 'o' reads /oʊ/ anyway (KOHL, not KOL).
                            vowel = 'oh' if self._scheme_index == 2 else 'o'
                    # Phonetic hiriq: long "ee" only when hiriq male (a yod mater
                    # follows, e.g. נָבִיא → nah-VEE). A bare/closed-syllable hiriq
                    # is short — render "i" so מִשְׁפָּט reads mish-PAHT, not
                    # meesh-PAHT. (SBL/Simple keep their single 'i'.)
                    if (mark == 'ִ' and self._scheme_index == 2
                            and not self._followed_by_yod_mater(chars, index)):
                        # Qere-perpetuum -ayi- (יְרוּשָׁלִַם): a hiriq stacked
                        # under the same consonant as a patach/qamats reads /aji/;
                        # insert a "y" glide so the a-vowel and i don't collide in
                        # hiatus ("LAHIM" → "LAH-yim").
                        stacked = 'ַ' in marks or 'ָ' in marks
                        vowel = 'yi' if stacked else 'i'
                    # Phonetic tsere: plain tsere is modern /e/ (כֹּהֵן →
                    # koh-HEN, not koh-HEYN). Only tsere male — a yod mater
                    # follows — diphthongizes to "ey" (בֵּית → beyt, אֵין →
                    # eyn). (SBL/Simple keep their single value.)
                    if (mark == 'ֵ' and self._scheme_index == 2
                            and not self._followed_by_yod_mater(chars, index)):
                        vowel = 'eh' if self._phonetic_open_syllable(chars, index) else 'e'
                    # Phonetic /aj/ diphthong: patach or qamats-gadol + a
                    # syllable-closing consonantal yod is the glide (laylah →
                    # LAI-lah, ḥay → KHAI, ʾadonai → ah-doh-NAI, Sinai → see-NAI).
                    # Emit the whole "ai" digraph here; the glide yod is skipped
                    # in the main loop so it does not also spell a "y" ("aiy").
                    # English word-final "-ai" cues /aɪ/ (Sinai, chai) where
                    # "-ay" would misread as /eɪ/ (day). A yod with its own vowel
                    # (bayit) is excluded by _followed_by_diphthong_yod(); qamats
                    # qatan (already 'o' above) never diphthongizes.
                    if (mark in ('ַ', 'ָ') and self._scheme_index == 2
                            and not (mark == 'ָ' and self._is_qamats_qatan(chars, index))
                            and self._followed_by_diphthong_yod(chars, index)):
                        vowel = 'ai'
                    # Phonetic open-syllable "eh": segol and vocal shva read
                    # /e/ (bed), but a bare English 'e' in an open syllable
                    # reads /iː/ (me, she). Emit "eh" in open syllables; closed
                    # syllables keep 'e' (BEN, SHEM). A vocal shva always opens
                    # a syllable, so it is always "eh".
                    if self._scheme_index == 2:
                        if mark == '\u05B0':
                            vowel = 'eh'
                        elif mark == '\u05B6' and self._phonetic_open_syllable(chars, index):
                            vowel = 'eh'
                    # Special handling for shva
                    if mark == '\u05B0':  # Shva
                        if self._is_vocal_shva(char, marks, chars, index):
                            vowels.append(vowel)
                        # Silent shva: don't add anything
                    else:
                        vowels.append(vowel)
        
        # Mater-lengthening for SBL academic: hiriq+yod → î, tsere+yod → ê, segol+yod → ê.
        # We detect this by looking for a yod immediately after the current consonant's marks
        # that _is_mater_lectionis() would skip.
        if (chars is not None and index is not None
                and self._scheme_index == 0  # SBL only
                and vowels):
            j = index + 1
            while j < len(chars) and self._is_combining_mark(chars[j]):
                j += 1
            if j < len(chars) and chars[j] in 'יו' and self._is_mater_lectionis(chars, j):
                _LONG = {'i': 'î', 'ē': 'ê', 'e': 'ê'}
                last = vowels[-1]
                if last in _LONG:
                    vowels[-1] = _LONG[last]

        # Handle vav as vowel letter (mater lectionis)
        if char == '\u05D5':  # Vav
            has_holam_haser = '\u05BA' in marks  # holam haser FOR VAV
            if '\u05B9' in marks or has_holam_haser:  # Holam on vav
                # Consonantal vav bearing holam (vav = /w/,/v/ + o) vs. holam
                # male (a mater supplying the *preceding* consonant's o). When
                # that preceding consonant already carries its own vowel the vav
                # can't be its mater -- it is a consonant + holam: an ayin with
                # qamats + vav-holam reads 'awon'/'avon', not 'aon'. U+05BA
                # (holam haser for vav) exists precisely to mark this consonantal
                # reading, so it forces the consonant regardless of context.
                if has_holam_haser or self._prev_consonant_has_vowel(chars, index):
                    holam = HEBREW_VOWELS['\u05B9'][self._scheme_index]  # o / o / oh
                    return consonant + holam
                # Holam male: emit the plene o vowel only (the vav is silent).
                # In Phonetic a following consonantal glide yod makes this the
                # /oj/ diphthong (goy, oy) -- emit "oy"; the yod is then skipped.
                if self._scheme_index == 2 and self._followed_by_diphthong_yod(chars, index):
                    return 'oy'
                return 'ô' if self._scheme_index == 0 else ('oh' if self._scheme_index == 2 else 'o')
            elif (has_dagesh
                    and not any('ְ' <= m <= 'ֻ' or m == 'ׇ' for m in marks)
                    and not self._prev_consonant_has_vowel(chars, index)):
                # Shuruk: vav+dagesh with no vowel point of its own, supplying /u/
                # to a vowel-less preceding consonant (or word-initially, e.g.
                # וּבְ). When the preceding consonant already carries a vowel — the
                # qibbuts in the pual מְצֻוּוֹת — the dagesh is forte and the vav is a
                # doubled consonant, not shuruk; fall through to gemination below.
                return 'û' if self._scheme_index == 0 else ('oo' if self._scheme_index == 2 else 'u')
        
        # Note: Yod as mater lectionis is handled by _is_mater_lectionis() in transliterate()
        # If we get here, the yod is consonantal, so output it normally with any vowels
        
        # Handle dagesh forte (gemination) - double the consonant
        # Dagesh forte occurs in non-BeGaD KeFaT letters, or in BeGaD KeFaT after a vowel
        if has_dagesh and char not in ['\u05D0', '\u05D4', '\u05D7', '\u05E2', '\u05E8']:
            # These letters (א ה ח ע ר) cannot take dagesh forte (gutturals + resh)
            # For BeGaD KeFaT, dagesh can be either lene (hardening) or forte (doubling)
            # We check if previous letter had a vowel - if so, it's likely dagesh forte
            if chars is not None and index is not None:
                has_preceding_vowel = False
                for k in range(index - 1, -1, -1):
                    if self._is_hebrew(chars[k]):
                        # Check if this consonant had a vowel
                        for m in range(k + 1, index):
                            if chars[m] in ['\u05B4', '\u05B5', '\u05B6', '\u05B7', '\u05B8', '\u05B9', '\u05BB']:
                                has_preceding_vowel = True
                                break
                        break
                    if chars[k] != '/' and not self._is_combining_mark(chars[k]):
                        break  # the word before
                
                # Double consonant for dagesh forte (non-BeGaD KeFaT, or BeGaD KeFaT after vowel).
                # Simple skips doubling for digraphs (sh, ts) — `shshamayim`
                # reads worse than the un-doubled form. Phonetic drops gemination
                # ENTIRELY: modern Israeli Hebrew has no doubling, and a syllable-
                # initial doubled cluster (shah-BBAHT, vah-YYOH-mer) is unreadable.
                # SBL keeps the doubling because its single-codepoint forms (š, ṣ)
                # double cleanly and academic transliteration marks the forte.
                if char not in BEGADKEFAT or has_preceding_vowel:
                    if self._scheme_index == 0 or (self._scheme_index == 1 and len(consonant) == 1):
                        consonant = consonant + consonant

        # Handle furtive patach - patach under word-final guttural is pronounced BEFORE the consonant
        # e.g., רוּחַ = ruach (not rucha), שָׁמֵעַ = shamea (not shama)
        FURTIVE_GUTTURALS = {'\u05D7', '\u05E2'}  # ח, ע (ה with mappiq handled separately)
        if char in FURTIVE_GUTTURALS and '\u05B7' in marks:  # Patach under guttural
            # Check if word-final
            is_word_final = True
            if chars is not None and index is not None:
                for k in range(index + 1, len(chars)):
                    if self._is_hebrew(chars[k]):
                        is_word_final = False
                        break
                    elif not self._is_combining_mark(chars[k]):
                        break
            
            if is_word_final:
                # Furtive patach: vowel comes BEFORE consonant. The
                # moved vowel is a transitional ultrashort 'a' regardless
                # of scheme (traditional 'ach', 'ruach', 'shamea'). The
                # FILTER target tracks the scheme's full patach mapping
                # ('ah' in phonetic, 'a' in SBL/simple) so the would-
                # have-been-emitted full vowel doesn't double-render
                # at the tail of the consonant.
                patach_emit = 'ah' if self._scheme_index == 2 else 'a'
                patach_full = HEBREW_VOWELS['\u05B7'][self._scheme_index]
                vowels = [v for v in vowels if v != patach_full]
                return patach_emit + consonant + ''.join(vowels)
        
        # Also handle ה with mappiq (dagesh in final he) - it can have furtive patach
        if char == '\u05D4' and has_dagesh and '\u05B7' in marks:  # He with mappiq and patach
            is_word_final = True
            if chars is not None and index is not None:
                for k in range(index + 1, len(chars)):
                    if self._is_hebrew(chars[k]):
                        is_word_final = False
                        break
                    elif not self._is_combining_mark(chars[k]):
                        break
            
            if is_word_final:
                # See chet/ayin branch above — emit short 'a',
                # filter the scheme's full patach value.
                patach_emit = 'ah' if self._scheme_index == 2 else 'a'
                patach_full = HEBREW_VOWELS['\u05B7'][self._scheme_index]
                vowels = [v for v in vowels if v != patach_full]
                return patach_emit + consonant + ''.join(vowels)

        return consonant + ''.join(vowels)

    def _followed_by_yod_mater(self, chars: list, index: int) -> bool:
        """True if the consonant at ``index`` is immediately followed (after its
        own combining marks) by a yod acting as a mater lectionis — i.e. the
        vowel here is *male* (written long, e.g. hiriq male in נָבִיא)."""
        if chars is None or index is None:
            return False
        j = index + 1
        while j < len(chars) and self._is_combining_mark(chars[j]):
            j += 1
        return (j < len(chars) and chars[j] in 'יו'
                and self._is_mater_lectionis(chars, j))

    def _followed_by_diphthong_yod(self, chars: list, index: int) -> bool:
        """True if the consonant at ``index`` is immediately followed by a
        consonantal yod that closes the syllable — one carrying no vowel of its
        own beyond a silent shva. With a preceding patach this is the /ay/
        diphthong (laylah, ḥay, ʾadonai, Sinai): the phonetic scheme renders it
        "ay" rather than spelling the patach's full "ah" plus a separate glide
        "y" ("ahy"/"LAHY"). A yod that carries its own vowel is a real consonant
        onset (bayit → BAH-yit), and a yod mater (hiriq/tsere male) only
        lengthens the vowel — neither is a diphthong glide, so both return False.
        """
        if chars is None or index is None:
            return False
        j = index + 1
        while j < len(chars) and self._is_combining_mark(chars[j]):
            j += 1
        if j >= len(chars) or chars[j] != 'י':  # not a yod
            return False
        if self._is_mater_lectionis(chars, j):        # hiriq/tsere male, not a glide
            return False
        # Before a word-medial yod with shewa, holam and unstressed qamats are long, so the shewa is vocal
        # (אֹיְבִים ʾōyǝḇîm, הָיְתָה hāyǝṯāh). Patach (לַיְלָה) and stressed qamats (לָ֑יְלָה) close the syllable.
        if SHEWA in self._marks_after(chars, j) and not self._is_last_consonant(chars, j):
            own = self._marks_after(chars, index)
            if '\u05B9' in own or (QAMATS in own and not self._qamats_closes_before_yod(chars, index)):
                return False
        # The yod must be vowelless (bare, or a silent shva). Any real vowel
        # point on it makes it a consonant onset (bayit, ayin), not a glide.
        for k in range(j + 1, len(chars)):
            m = chars[k]
            if not self._is_combining_mark(m):
                break
            if m == DAGESH:  # a doubled yod opens the next syllable (הַיְּהוּדִים)
                return False
            if m == 'ְ':  # silent shva — not a vowel
                continue
            if 'ֱ' <= m <= 'ֻ' or m == 'ׇ':  # any real vowel point
                return False
        # A vav vowel after the yod is the yod's own vowel (הָיוּ hāyû, אֲרָיוֹת ʾărāyôṯ); a bare vav is not (אֵלָיו).
        after = self._marks_after(chars, j)
        k = j + 1 + len(after)
        return not (SHEWA not in after and k < len(chars) and chars[k] == 'ו'
                    and {DAGESH, '\u05B9'} & set(self._marks_after(chars, k)))

    def _is_last_consonant(self, chars: list, index: int) -> bool:
        return self._word_consonants(chars, index)[0][-1][0] == index

    def _qamats_closes_before_yod(self, chars: list, index: int) -> bool:
        """Is the qamats at ``index`` the pausal form of a patach before yod (לָ֑יְלָה for לַיְלָה)? It is when it
        bears the stress; without accents, only laylah, the one common word of the kind, is taken to be."""
        word, _ = self._word_consonants(chars, index)
        if ''.join(chars[k] for k, _ in word).endswith('היתה'):
            return False  # hāyǝṯāh, even with its stress drawn back (הָ֣יְתָה)
        stressed = self._stressed_consonant(chars, index)
        if stressed is not None:
            return stressed == index
        return ''.join(chars[k] for k, _ in word).endswith('לילה')

    def _is_phonetic_diphthong_glide_yod(self, chars: list, index: int) -> bool:
        """Phonetic only: is the yod at ``index`` the closing glide of an /aj/
        or /oj/ diphthong (ḥay, laylah, goy)? Such a yod is folded into the
        preceding vowel's digraph (ai / oy) and skipped, so it does not also
        spell a bare 'y'. It must be a real consonantal glide (per
        _followed_by_diphthong_yod) whose preceding vowel is patach /
        qamats-gadol (/aj/) or holam (/oj/)."""
        if self._scheme_index != 2 or chars is None or index is None:
            return False
        if index >= len(chars) or chars[index] != 'י':
            return False
        prev = None
        for k in range(index - 1, -1, -1):
            if self._is_hebrew(chars[k]):
                prev = k
                break
            if not self._is_combining_mark(chars[k]):
                return False  # word boundary before any consonant
        if prev is None or not self._followed_by_diphthong_yod(chars, prev):
            return False
        prev_marks = [chars[m] for m in range(prev + 1, index)
                      if self._is_combining_mark(chars[m])]
        has_a = ('ַ' in prev_marks
                 or ('ָ' in prev_marks and not self._is_qamats_qatan(chars, prev)))
        has_o = ('ֹ' in prev_marks or 'ֺ' in prev_marks)
        return has_a or has_o

    def _phonetic_open_syllable(self, chars: list, index: int) -> bool:
        """Phonetic only: does the consonant at ``index`` sit in an OPEN
        syllable (its vowel not closed by a coda)? Picks "eh" vs "e" for
        segol / plain tsere / vocal shva — a bare 'e' in an open syllable
        misreads as /iː/ (me, she), so open syllables take "eh". A following
        vowel-bearing consonant (or a mater / word end) leaves the syllable
        open; a vowel-less coda (silent shva, bare final consonant) closes
        it."""
        if chars is None or index is None:
            return True
        j = index + 1
        while j < len(chars) and self._is_combining_mark(chars[j]):
            j += 1
        if j >= len(chars) or not self._is_hebrew(chars[j]):
            return True  # word-final CV, or a non-consonant follows -> open
        if self._is_mater_lectionis(chars, j):
            return True  # a mater vowel-letter (silent he, vav/yod) -> open
        next_marks = []
        k = j + 1
        while k < len(chars) and self._is_combining_mark(chars[k]):
            next_marks.append(chars[k])
            k += 1
        if any('\u05B1' <= m <= '\u05BB' or m == '\u05C7' for m in next_marks):
            return True  # next consonant has a full vowel -> new syllable
        if k < len(chars) and chars[k] == 'ו' and {'\u05B9', DAGESH} & self._marks_after(chars, k) and not (
                {SHEWA} & set(next_marks) or FULL_VOWELS - {'\u05B9'} & self._marks_after(chars, k)):
            return True  # the next consonant's vowel is the vav's -> new syllable
        if '\u05B0' in next_marks and self._is_vocal_shva(chars[j], next_marks, chars, j):
            return True  # next consonant has a vocal shva -> new syllable
        return False     # next consonant is a coda -> this syllable is closed

    def _prev_consonant_has_vowel(self, chars: list, index: int) -> bool:
        """Does the Hebrew consonant immediately before ``index`` (within the
        same word) carry a vowel point of its own? Distinguishes shuruk (the
        vav supplies /u/ to a vowel-less consonant) from a consonantal vav
        doubled by dagesh forte after a real vowel."""
        if chars is None or index is None:
            return False
        marks_between = []
        for k in range(index - 1, -1, -1):
            ch = chars[k]
            if self._is_hebrew(ch):
                return any(
                    'ְ' <= m <= 'ֻ' or m == 'ׇ'
                    for m in marks_between
                )
            if ch == '/':
                continue  # morphhb morpheme separator stays within the word
            if self._is_combining_mark(ch):
                marks_between.append(ch)
                continue
            break  # word boundary (space, maqaf, punctuation)
        return False

    def _marks_after(self, chars: list, index: int) -> set:
        """The combining marks on the consonant at ``index``."""
        marks = set()
        for k in range(index + 1, len(chars)):
            if not self._is_combining_mark(chars[k]):
                break
            marks.add(chars[k])
        return marks

    def _is_final_bare_vav(self, chars: list, index: int) -> bool:
        """Is the pointless yod at ``index`` followed only by a word-final vav without a vowel (עָלָיו)?"""
        word, _ = self._word_consonants(chars, index)
        at = [k for k, _ in word].index(index)
        points = FULL_VOWELS | {SHEWA, DAGESH}
        return (at == len(word) - 2 and chars[word[-1][0]] == 'ו'
                and not points & set(word[at][1]) and not points & set(word[-1][1]))

    def _is_mater_lectionis(self, chars: list, index: int) -> bool:
        """
        Check if the character at index is a mater lectionis (vowel letter).
        
        Matres lectionis:
        - Yod after hiriq (חִירִיק מָלֵא) - yod just lengthens the /i/
        - Yod after tsere (צֵירֵי מָלֵא) - yod just lengthens the /e/
        - Vav with holam (חוֹלָם מָלֵא) - handled elsewhere
        - Vav with shuruk - handled elsewhere
        - He at end of word after qamats/segol - handled elsewhere
        - Aleph after certain vowels (often silent)
        """
        if index <= 0 or index >= len(chars):
            return False
        
        char = chars[index]
        
        # Look back for the previous consonant and its vowels
        prev_consonant_idx = None
        prev_vowels = []
        for j in range(index - 1, -1, -1):
            if self._is_hebrew(chars[j]):
                prev_consonant_idx = j
                # Collect vowels between prev consonant and current char
                for k in range(j + 1, index):
                    if self._is_combining_mark(chars[k]):
                        prev_vowels.append(chars[k])
                break
            elif self._is_combining_mark(chars[j]):
                prev_vowels.append(chars[j])
            elif chars[j] != '/':
                break  # the word before
        
        # Yod as mater lectionis
        if char == '\u05D9':  # Yod
            # Check if this is word-initial - if so, it's NOT mater lectionis
            is_word_initial = True
            for k in range(index - 1, -1, -1):
                if self._is_hebrew(chars[k]):
                    is_word_initial = False
                    break
                elif not self._is_combining_mark(chars[k]):
                    # Hit a non-mark character (space, punctuation, etc.)
                    break
            
            if is_word_initial:
                return False  # Word-initial yod is always consonantal

            # A yod bearing its OWN dagesh (forte doubling, as in -iyya-) or
            # its own vowel point is a consonant, not a mater lengthening the
            # previous vowel. Without this guard a yod after hiriq/tsere/segol
            # is always read as a mater, dropping the consonant AND its vowel
            # (aliyah lost its -yah, Zion its -y-).
            own_marks = []
            for k in range(index + 1, len(chars)):
                if self._is_combining_mark(chars[k]):
                    own_marks.append(chars[k])
                else:
                    break
            if any(m == DAGESH or '\u05B0' <= m <= '\u05BB' or m == '\u05C7'
                   for m in own_marks):
                return False  # consonantal yod, not a mater lectionis
            
            # After hiriq = hiriq male (long i)
            if '\u05B4' in prev_vowels:
                return True
            # After tsere = tsere male (long e)  
            if '\u05B5' in prev_vowels:
                return True
            # After segol in some cases
            if '\u05B6' in prev_vowels:
                return True
        
            # The -āyw suffix ("his") is read -av: its yod is silent.
            if (self.options.scheme != TransliterationScheme.SBL and QAMATS in prev_vowels
                    and self._is_final_bare_vav(chars, index)):
                return True

        # הִוא, the Torah's spelling of hî ("she"), is always read as if it had a yod.
        if (char == 'ו' and prev_consonant_idx is not None and chars[prev_consonant_idx] == 'ה'
                and '\u05B4' in prev_vowels and not self._marks_after(chars, index) & (FULL_VOWELS | {SHEWA, DAGESH})):
            word, _ = self._word_consonants(chars, index)
            if word[-1][0] > index and word[-2][0] == index and chars[word[-1][0]] == 'א':
                return True

        # The second shin of Issachar (יִשָּׂשכָר) has no dot and is not read.
        if (char == 'ש' and self._text_has_nikkud and prev_consonant_idx is not None
                and chars[prev_consonant_idx] == 'ש'
                and not self._marks_after(chars, index) & (FULL_VOWELS | {SHEWA, SHIN_DOT, SIN_DOT})):
            return True

        # Vav after a quiescent aleph only spells the holam already read (חַטֹּאות, שְׂמֹאול).
        if char == 'ו' and prev_consonant_idx is not None and chars[prev_consonant_idx] == 'א':
            own_marks = self._marks_after(chars, index)
            if not set(prev_vowels) & (FULL_VOWELS | {SHEWA}) and not own_marks & (FULL_VOWELS | {SHEWA, DAGESH}):
                before = self._word_consonants(chars, index)[0]
                at = [k for k, _ in before].index(prev_consonant_idx)
                return at > 0 and '\u05B9' in before[at - 1][1]

        # Aleph as mater lectionis. SBL §5.1.1 academic always emits ʾ even
        # when phonologically silent, so we only treat aleph as mater for Simple/Phonetic.
        if char == '\u05D0' and self.options.scheme != TransliterationScheme.SBL:
            aleph_vowels = []
            for k in range(index + 1, len(chars)):
                if self._is_combining_mark(chars[k]):
                    aleph_vowels.append(chars[k])
                else:
                    break

            word, _ = self._word_consonants(chars, index)
            following = [(chars[k], m) for k, m in word if k > index][:1]
            if set(prev_vowels) & (FULL_VOWELS | {SHEWA}) and following and following[0][0] == 'ו' and not {SHEWA} & set(following[0][1]) and (
                    '\u05B9' in following[0][1] or DAGESH in following[0][1]):
                return False  # the aleph opens the syllable that the vav spells (מְאוּמָה)

            if prev_vowels and not any(v in aleph_vowels for v in
                ['\u05B0', '\u05B1', '\u05B2', '\u05B3', '\u05B4', '\u05B5',
                 '\u05B6', '\u05B7', '\u05B8', '\u05B9', '\u05BB']):
                return True
        
        # He as mater lectionis (silent at end of word after vowel)
        if char == '\u05D4':  # He
            # If preserve_final_he is True, don't treat as mater lectionis —
            # UNLESS phonetic scheme is active, where silent final he is
            # always treated as mater so "SEH-lah" doesn't render as
            # "SEH-lahh" (the final h is silent in pronunciation).
            if (self.options.preserve_final_he
                    and self.options.scheme != TransliterationScheme.PHONETIC):
                return False
            
            # Check if this is word-final
            is_final = True
            for k in range(index + 1, len(chars)):
                if self._is_hebrew(chars[k]):
                    is_final = False
                    break
                elif not self._is_combining_mark(chars[k]):
                    break
            
            if is_final and prev_vowels:
                # Final he after a vowel is typically mater lectionis
                # Exception: if He has a mappiq (dagesh in final he), it's consonantal
                he_marks = []
                for k in range(index + 1, len(chars)):
                    if self._is_combining_mark(chars[k]):
                        he_marks.append(chars[k])
                    else:
                        break
                
                # A he with a vowel of its own is a consonant too (מִגְרָשֶׁהָ).
                if DAGESH not in he_marks and not FULL_VOWELS & set(he_marks):
                    return True
        
        return False
    
    @staticmethod
    def _is_qamats_candidate(word: list, at: int) -> bool:
        """Could the qamats on consonant ``at`` of ``word`` be short: before a consonant with shewa (and another
        vowel after it), a doubled consonant, or a hataf qamats?"""
        if QAMATS not in word[at][1] or at + 1 >= len(word):
            return False
        marks = word[at + 1][1]
        if HATAF_QAMATS in marks:
            return True
        # A vav vowel's own mark is the holam or dagesh on the vav.
        vowel_follows = any((FULL_VOWELS | {DAGESH}) & set(later) for _, later in word[at + 2:])
        if SHEWA in marks and not FULL_VOWELS & set(marks):
            return vowel_follows
        return DAGESH in marks and (bool(FULL_VOWELS & set(marks)) or vowel_follows)

    def _is_qamats_qatan(self, chars: list, index: int) -> bool:
        """
        Determine if a qamats (ָ) is qamats qatan (short o) or qamats gadol (long a).

        Qamats qatan stands in a closed unstressed syllable. So a qamats with the stress or a meteg is gadol, and
        one before a hataf qamats (צָהֳרַיִם) or in kol before maqaf (כָּל־) is qatan. Where the pointing leaves
        both open (חָכְמָה wisdom, אָכְלָה she ate), the bundled qamats lexicon decides; for a word it does not have,
        the letter after the shewa does: a spirant begadkefat shows a vocal shewa, so an open syllable (יָלְדָה).
        """
        if chars is None or index is None:
            return False

        # A qamats before a syllable-closing glide yod is the /ay/ diphthong of laylah: always gadol.
        if self._followed_by_diphthong_yod(chars, index):
            return False

        word, before_maqaf = self._word_consonants(chars, index)
        at = [k for k, _ in word].index(index)
        key = self._pointed_key(chars, word)
        listed = _qatan_words().get(key + MAQAF if before_maqaf else key, _qatan_words().get(key))
        if listed is not None:
            return at in listed
        if at + 1 == len(word):
            return False  # open final syllable
        following, next_marks = chars[word[at + 1][0]], word[at + 1][1]
        known = _qamats_lexicon().get(self._pointed_key(chars, word))
        nth = sum(self._is_qamats_candidate(word, k) for k in range(at))
        known = known[nth] if known is not None and nth < len(known) and self._is_qamats_candidate(word, at) else None
        if HATAF_QAMATS in next_marks:
            return known in (None, 'o') and self._stressed_consonant(chars, index) != index
        joined = before_maqaf or not any('\u0591' <= m <= '\u05AF' for _, marks in word for m in marks)
        if ''.join(chars[k] for k, _ in word[at:]) == 'כל' and (before_maqaf or at == 0):
            return True
        # Before maqaf, or the space that the Codex sometimes has for it (לִשְׁאָל לוֹ).
        if (joined and at + 2 == len(word) and METEG not in word[at][1]
                and self._short_before_maqaf(chars, word)):
            return True
        stressed = self._stressed_consonant(chars, index)
        if stressed == index or METEG in word[at][1]:
            return False

        if at + 2 == len(word) and not FULL_VOWELS & set(next_marks):
            if following == 'א' or (following == 'ה' and DAGESH not in next_marks):
                return False  # a silent final letter leaves the syllable open
            if following == 'ו' and DAGESH in next_marks:
                return False
            # A hollow or geminate wayyiqtol or jussive has its stress on the prefix: וַיָּ֣קָם wayyāqom, תָּ֥שָׁב tāšoḇ.
            if at in (1, 2) and stressed == word[at - 1][0] and QAMATS in word[at - 1][1] and chars[stressed] in 'אינת':
                return True
            return (at == 2 and chars[word[0][0]] == 'ו' and '\u05B7' in word[0][1]
                    and DAGESH in word[1][1] and QAMATS in word[1][1])

        if not self._is_qamats_candidate(word, at):
            return False
        if known is not None:
            return known == 'o'
        if SHEWA in next_marks and DAGESH not in next_marks:
            if at + 4 == len(word) and chars[word[-1][0]] == 'ו' and DAGESH in word[-1][1]:
                return False  # the plural of the perfect: אָמְרוּ ʾāmǝrû
            after = chars[word[at + 2][0]]
            return FINAL_FORMS.get(after, after) not in BEGADKEFAT or DAGESH in word[at + 2][1]
        # Before a doubled consonant (חָנֵּנִי), only a known stress elsewhere shows that the syllable is unstressed.
        return stressed is not None

    def _pointed_key(self, chars: list, word: list) -> str:
        """The word's key in the bundled lexicons: letters and points, in NFC, without accents or meteg."""
        return unicodedata.normalize('NFC', self._strip_teamim(''.join(chars[k] + ''.join(m) for k, m in word)))

    def _short_before_maqaf(self, chars: list, word: list) -> bool:
        """Does maqaf leave the closed final qamats of ``word`` short? It does in verbs and nouns with an o-vowel
        (אֱמָר־ ʾĕmor-, חָק־ ḥoq-), which the lexicon lists with their maqaf; other nouns keep a long ā (יָם־ yām-,
        מִשְׂגָּב־ miśgāḇ-)."""
        return _qamats_lexicon().get(self._pointed_key(chars, word) + MAQAF) == 'o'

    def _is_vocal_shva(self, char: str, marks: list, chars: list = None, index: int = None) -> bool:
        """
        Determine if a shva is vocal (na) or silent (nach).
        
        Rules:
        1. Shva at end of word is ALWAYS silent
        2. Shva at beginning of word is vocal
        3. Shva after a short vowel is silent (closes syllable)
        4. Shva after a long vowel is vocal
        5. Two shvas in a row: first is silent, second is vocal
        6. Shva under a dagesh hazaq letter is vocal
        """
        if not self.options.mark_shva_na:
            return True  # Treat all as vocal if not distinguishing
        
        if chars is None or index is None:
            return True  # Can't determine without context
        
        # Check if this is word-final (shva nach). morphhb-style "/" is a morpheme
        # separator, not a word boundary — keep scanning past it.
        is_final = True
        for k in range(index + 1, len(chars)):
            if self._is_hebrew(chars[k]):
                is_final = False
                break
            elif chars[k] == '/':
                continue
            elif not self._is_combining_mark(chars[k]):
                break
        
        if is_final:
            return False  # Final shva is always silent
        
        # Check if word-initial (no previous Hebrew consonants in this word)
        # Maqqef (־) acts as a word boundary for shva rules
        MAQQEF = '\u05BE'
        is_word_initial = True
        for k in range(index - 1, -1, -1):
            if self._is_hebrew(chars[k]):
                is_word_initial = False
                break
            elif chars[k] == MAQQEF:
                # Maqqef acts as word boundary - letter after maqqef is word-initial
                break
            elif not self._is_combining_mark(chars[k]):
                # Hit a non-mark character (space, punctuation, etc.)
                # If it's a delimiter, we're word-initial
                break

        if is_word_initial:
            return True  # Word-initial shva is vocal

        # A syllable-closing glide yod (the /ay/ of laylah, בַּלָּיְלָה) carries a
        # QUIESCENT (silent) shewa even after a qamats gadol — it must not be read
        # as vocal just because the preceding long vowel would otherwise make a
        # following shewa vocal. Only when the preceding consonant bears a
        # patach/qamats (the real /ay/ context) and this yod is its glide.
        if char == 'י':
            for k in range(index - 1, -1, -1):
                if self._is_hebrew(chars[k]):
                    kmarks = [chars[m] for m in range(k + 1, index)
                              if self._is_combining_mark(chars[m])]
                    if (('ַ' in kmarks or 'ָ' in kmarks)
                            and self._followed_by_diphthong_yod(chars, k)):
                        return False
                    break
                if not self._is_combining_mark(chars[k]):
                    break

        # Nothing is read after a shewa before a final silent aleph (חֵטְא, שָׁוְא).
        word, _ = self._word_consonants(chars, index)
        at = [k for k, _ in word].index(index)
        if (at + 2 == len(word) and chars[word[at + 1][0]] == 'א'
                and not (FULL_VOWELS | {SHEWA}) & set(word[at + 1][1])):
            return False

        # Shva with dagesh (usually vocal - dagesh hazaq)
        if DAGESH in marks:
            return True
        
        # Check for short vowel preceding this consonant
        SHORT_VOWELS = {'\u05B7', '\u05B6', '\u05B4', '\u05BB'}  # patach, segol, hiriq, qibbuts
        LONG_VOWELS = {'\u05B5', '\u05B9', '\u05BA'}  # tsere, holam, holam haser
        
        # A dagesh lene in the next begadkefat shows that the shewa before it is silent (יָלַדְתְּ, קָרְבָּן).
        if (at + 1 < len(word) and FINAL_FORMS.get(chars[word[at + 1][0]], chars[word[at + 1][0]]) in BEGADKEFAT
                and DAGESH in word[at + 1][1]):
            return False

        letters = ''.join(chars[k] for k, _ in word)
        if (self._pointed_key(chars, word) in _vocal_shewa_words()
                and not (QAMATS in word[at - 1][1] and self._is_qamats_qatan(chars, word[at - 1][0]))):
            return True
        # Meteg marks the long i of a verb whose root begins with yod: יִֽרְאוּ yirǝʾû "they fear", not יִרְאוּ "they see".
        if letters[at:] in ('ראו', 'רשו', 'שנו', 'געו') and letters[at - 1] in 'ית' and {'\u05B4', METEG} <= set(word[at - 1][1]):
            return True
        # Of two shewas together the first closes its syllable, whatever its vowel: בֵּלְטְשַׁאצַּר bēlṭǝšaʾṣṣar, קֹשְׁטְ qōšṭ.
        if at + 1 < len(word) and SHEWA in word[at + 1][1] and SHEWA not in word[at - 1][1]:
            return False
        # So does the letter before the feminine ending -nâ: תָּגֵלְנָה tāḡēlnāh.
        if letters[at + 1:] == 'נה' and letters.lstrip('ו')[0] == 'ת' and QAMATS in word[at + 1][1]:
            return False

        # Before the suffixes -ḵā and -ḵem a qibbuts, or a hiriq with meteg, is a long vowel written short: גְּבֻלְךָ
        # gǝḇulǝḵā, יְשִֽׂמְךָ yǝśimǝḵā. Another hiriq is short: שִׁמְךָ šimḵā, אֹיִבְךָ ʾōyiḇḵā.
        if (letters.endswith(('ך', 'כם')) and letters[at + 1:] in ('ך', 'כם') and at
                and ('\u05BB' in word[at - 1][1] or {'\u05B4', METEG} <= set(word[at - 1][1]))):
            return True

        # A silent aleph or yod does not close the syllable, so the vowel before it decides: וַיֹּאמְרוּ wayyōʾmǝrû,
        # בְּרִיתְךָ bǝrîṯǝḵā.
        points = FULL_VOWELS | {SHEWA, DAGESH}
        if at > 1 and chars[word[at - 1][0]] in 'אי' and not points & set(word[at - 1][1]):
            before = set(word[at - 2][1])
            if chars[word[at - 1][0]] == 'י':
                return bool(before & {'\u05B4', '\u05B5'})
            return bool(before & (LONG_VOWELS | {QAMATS}))

        prev_vowels = []
        prev_consonant_idx = None
        for k in range(index - 1, -1, -1):
            if self._is_hebrew(chars[k]):
                # Found previous consonant, collect its vowels
                prev_consonant_idx = k
                for m in range(k + 1, index):
                    if self._is_combining_mark(chars[m]) and chars[m] != DAGESH:
                        prev_vowels.append(chars[m])
                break
        
        # Special case: shva before an identical consonant is usually vocal
        # (e.g., הַלְלוּיָה - the shva before the second lamed is vocal)
        next_consonant = None
        for k in range(index + 1, len(chars)):
            if self._is_hebrew(chars[k]):
                next_consonant = chars[k]
                break
            elif not self._is_combining_mark(chars[k]):
                break
        
        if FINAL_FORMS.get(next_consonant, next_consonant) == char:
            return True  # Shva before identical consonant is vocal

        # Shureq (vowel-less vav with dagesh, e.g. conjunction וּ) is a long
        # vowel, so the shva after it is vocal: וּדְעוּ ûḏǝʿû, not ûḏʿû.
        if (prev_consonant_idx is not None and chars[prev_consonant_idx] == 'ו'
                and not any('\u05B0' <= v <= '\u05BB' or v == '\u05C7' for v in prev_vowels)
                and DAGESH in chars[prev_consonant_idx + 1:index]):
            return True
        
        # Consecutive shvas rule: if previous consonant also has shva, THIS shva is vocal
        # (First shva closes syllable, second shva opens next syllable)
        if '\u05B0' in prev_vowels:  # Previous consonant has shva
            return True  # Second of two consecutive shvas is vocal
        
        # A word whose stress is drawn back onto a long vowel keeps its vocal shewa: before a spirant (one with dagesh
        # returned above), or an ending -û or -ô, but not -nû "we", whose nun follows the whole root, or -hû.
        root_nun = letters.lstrip('ו') in ('נתנו', 'טמנו', 'שכנו')
        drawn_back = at + 1 < len(word) and letters[-2:] != 'הו' and (
            FINAL_FORMS.get(chars[word[at + 1][0]], chars[word[at + 1][0]]) in BEGADKEFAT
            or (at + 2 < len(word) and letters[-1] == 'ו' and {DAGESH, '\u05B9'} & set(word[-1][1])
                and (letters[-2] != 'נ' or root_nun)))

        # Qamats needs disambiguation the fixed sets can't provide: qamats
        # gadol (long a) takes a vocal shva, qamats qatan (short o) a silent
        # one (the qatan closes its syllable). Reuse the qatan detector on the
        # consonant that actually bears the qamats, so the shva and the vowel
        # agree -- '\u05d7\u05b8\u05db\u05b0\u05de\u05b8\u05d4' stays silent,
        # '\u05e9\u05c1\u05b8\u05de\u05b0\u05e8\u05d5\u05bc' becomes vocal.
        if '\u05B8' in prev_vowels and prev_consonant_idx is not None:
            if (self.options.handle_qamats_qatan
                    and self._is_qamats_qatan(chars, prev_consonant_idx)):
                return False  # qamats qatan -> silent shva (closed syllable)
            # A stressed qamats is the pausal form of a short vowel, so closed (שָׁמָ֑עְתִּי, אָ֑רְצָה), but not in a verb
            # whose stress is drawn back (נָ֣גְעָה nāḡǝʿāh), which the lexicon tells apart.
            known = _qamats_lexicon().get(self._pointed_key(chars, word), '')
            nth = sum(self._is_qamats_candidate(word, k) for k in range(at - 1))
            if known[nth:nth + 1] == 'a':
                return True
            if known[nth:nth + 1] == 'c':
                return False
            return drawn_back or self._stressed_consonant(chars, index) != prev_consonant_idx

        # If previous vowel was short, shva is silent
        if any(v in SHORT_VOWELS for v in prev_vowels):
            return False
        
        # If previous vowel was long, shva is vocal, unless the stress closes its syllable before the
        # endings -â and -nâ (קֵ֖דְמָה qēḏmāh, תַּעֲמֹ֛דְנָה)
        if any(v in LONG_VOWELS for v in prev_vowels):
            closed = (letters[-1] in 'האן' or letters[-2:] == 'נו'
                      or letters[-2:] == 'ני' and '\u05B4' in word[-2][1]) and self._stressed_consonant(chars, index) == prev_consonant_idx
            return drawn_back or not closed
        
        # Default: assume silent for closed syllables
        return False
    
    def _post_process(self, text: str) -> str:
        """Apply post-processing rules to the transliterated text."""

        # NOTE: the divine name is handled structurally via the sentinel in
        # transliterate()/_render_divine_name(), not by a fragile regex here.

        # Collapse runs of 3+ identical vowels: silent gutturals dropping out
        # (Simple/Phonetic) can stack identical vowels; in SBL such runs only
        # arise from transcription errors.
        text = re.sub(r'([aeiou])\1{2,}', r'\1', text)

        return text.strip()
    
    def transliterate_word(self, word: str) -> str:
        """Transliterate a single Hebrew word."""
        return self.transliterate(word)
    
    def transliterate_verse(self, verse: str) -> str:
        """Transliterate a full verse, preserving spacing and punctuation."""
        return self.transliterate(verse)


def analyze_hebrew_word(word: str) -> dict:
    """
    Analyze a Hebrew word and return detailed information.
    
    Returns dict with:
        - consonants: list of consonants
        - vowels: list of vowels  
        - has_dagesh: letters with dagesh
        - transliterations: dict of different schemes
    """
    analysis = {
        'original': word,
        'consonants': [],
        'vowels': [],
        'dagesh_letters': [],
        'transliterations': {}
    }
    
    for char in word:
        if '\u05D0' <= char <= '\u05EA':
            analysis['consonants'].append(char)
        elif '\u05B0' <= char <= '\u05BB':
            analysis['vowels'].append(char)
        elif char == DAGESH:
            if analysis['consonants']:
                analysis['dagesh_letters'].append(analysis['consonants'][-1])
    
    # Generate all transliteration schemes
    for scheme in TransliterationScheme:
        options = TransliterationOptions(scheme=scheme)
        transliterator = HebrewTransliterator(options)
        analysis['transliterations'][scheme.value] = transliterator.transliterate(word)
    
    return analysis


# Convenience functions
def transliterate_sbl(text: str) -> str:
    """Quick transliteration using SBL scheme."""
    return HebrewTransliterator(TransliterationOptions(scheme=TransliterationScheme.SBL)).transliterate(text)


def transliterate_simple(text: str) -> str:
    """Quick transliteration using simple scheme."""
    return HebrewTransliterator(TransliterationOptions(scheme=TransliterationScheme.SIMPLE)).transliterate(text)


def transliterate_phonetic(text: str) -> str:
    """Quick transliteration using phonetic scheme."""
    return HebrewTransliterator(TransliterationOptions(scheme=TransliterationScheme.PHONETIC)).transliterate(text)


# Demo / CLI
if __name__ == "__main__":
    # Example Hebrew texts
    examples = [
        ("בְּרֵאשִׁית", "Genesis (In the beginning)"),
        ("יְהוָה", "YHWH (the LORD)"),
        ("שָׁלוֹם", "Shalom (peace)"),
        ("תּוֹרָה", "Torah (instruction/law)"),
        ("אֱלֹהִים", "Elohim (God)"),
        ("מֶלֶךְ", "Melek (king)"),
        ("דָּבָר", "Davar (word/thing)"),
        ("נָבִיא", "Navi (prophet)"),
        ("כֹּהֵן", "Kohen (priest)"),
        ("מִשְׁפָּט", "Mishpat (judgment)"),
    ]
    
    print("=" * 70)
    print("Hebrew Transliteration Program")
    print("=" * 70)
    print()
    
    # Create transliterators for each scheme
    schemes = [
        (TransliterationScheme.SBL, "SBL (Academic)"),
        (TransliterationScheme.SIMPLE, "Simple"),
        (TransliterationScheme.PHONETIC, "Phonetic"),
    ]
    
    for hebrew, description in examples:
        print(f"Hebrew: {hebrew}  ({description})")
        print("-" * 50)
        for scheme, scheme_name in schemes:
            options = TransliterationOptions(scheme=scheme)
            transliterator = HebrewTransliterator(options)
            result = transliterator.transliterate(hebrew)
            print(f"  {scheme_name:15} → {result}")
        print()
    
    # Interactive mode
    print("=" * 70)
    print("Enter Hebrew text to transliterate (or 'quit' to exit):")
    print("=" * 70)
    
    while True:
        try:
            user_input = input("\nHebrew > ").strip()
            if user_input.lower() in ('quit', 'exit', 'q'):
                break
            if not user_input:
                continue
                
            print("\nTransliterations:")
            for scheme, scheme_name in schemes:
                options = TransliterationOptions(scheme=scheme)
                transliterator = HebrewTransliterator(options)
                result = transliterator.transliterate(user_input)
                print(f"  {scheme_name:15} → {result}")
            
            # Word analysis
            print("\nWord Analysis:")
            analysis = analyze_hebrew_word(user_input)
            print(f"  Consonants: {' '.join(analysis['consonants'])}")
            print(f"  Vowels: {' '.join(analysis['vowels']) if analysis['vowels'] else '(none/unpointed)'}")
            if analysis['dagesh_letters']:
                print(f"  Dagesh in: {' '.join(analysis['dagesh_letters'])}")
                
        except EOFError:
            break
        except KeyboardInterrupt:
            print("\n")
            break
    
    print("\nשָׁלוֹם! (Shalom!)")