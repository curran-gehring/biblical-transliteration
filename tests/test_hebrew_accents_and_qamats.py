"""Stress, qamats and shewa in accented (cantillated) biblical text.

Every form is as the Westminster Leningrad Codex writes it. Each was wrong in FirstWord's interlinear on 2026-12-29.
"""
import pytest

from biblical_transliteration import HebrewScheme, HebrewTransliterator

HEB = HebrewTransliterator()


def sbl(text):
    return HEB.transliterate(text, HebrewScheme.SBL)


def simple(text):
    return HEB.transliterate(text, HebrewScheme.SIMPLE)


def phonetic(text):
    return HEB.transliterate(text, HebrewScheme.PHONETIC)


@pytest.mark.parametrize("word, expected", [
    # The last accent on the word marks the stress; an earlier one is secondary.
    ("רְשָׁ֫עִ֥ים", "reh-shah-EEM"),
    ("חֶ֫פְצ֥וֹ", "ḥef-TSOH"),
    ("הַכֹּ֣הֲנִ֔ים", "hah-koh-hah-NEEM"),
    # Geresh muqdam is prepositive: it sits on the first letter.
    ("לֵ֝צִ֗ים", "leh-TSEEM"),
    ("כַּ֝מֹּ֗ץ", "kah-MOHTS"),
    ("וְ֝חַטָּאִ֗ים", "veh-ḥah-tah-EEM"),
    # Two pashtas: the first marks the stress.
    ("תֹ֙הוּ֙", "TOH-hoo"),
    # An oleh after another accent of the word is not the stress.
    ("מִמִּשְׁפַּ֪חַ֫ת", "mi-mish-PAH-ḥaht"),
    # A furtive or a helping patach is not a syllable to count.
    ("וְשֹׁ֥לֵֽחַ", "veh-SHOH-leh-ahḥ"),
    ("וַיַּ֣עַשׂוּ", "vah-YAH-ah-soo"),
    ("ק֭וּמָֽה", "koo-MAH"),
    # One pashta: the stress is on the last syllable, or it would be written twice.
    ("מִכְסֶה֙", "mikh-SEH"),
    ("וּבָאתָ֙", "oo-vah-TAH"),
    ("לַשֵּׁדִים֙", "lah-sheh-DEEM"),
    ("וַאֲחִיטוּב֙", "vah-ah-ḥee-TOOV"),
    # Silluq (a meteg on a verse-final word, which has no other accent) marks the stress.
    ("הַזֶּֽה", "hah-ZEH"),
    ("לָכֶֽם", "lah-KHEM"),
    ("אֱלֹהֵיכֶֽם", "eh-loh-hey-KHEM"),
    ("סֶֽלָה", "SEH-lah"),
    ("וַיֹּאמַֽר", "vah-yoh-MAHR"),
    ("מֹשֶֽׁה", "moh-SHEH"),
    ("יַצְלִֽיחַ", "yahts-LEE-ahḥ"),
    ("יְר֣אוּ", "yeh-ROO"),
    ("צָפ֑וֹנָה", "tsah-FOH-nah"),
    ("ק֥וּמִי", "KOO-mee"),
    ("הַֽמַּחֲנֶה", "hah-mah-ḥah-NEH"),       # no accent: a meteg this early cannot be silluq
    ("מְא֔וּמָה", "meh-OO-mah"),            # an accent on a silent aleph before shureq
    # Only a positional accent: the lexicon decides, and never puts the stress on a shewa.
    ("וְאֵת֙", "veh-ET"),
    ("מָלַךְ֙", "mah-LAHKH"),
    ("וַיֹּאמֶר֩", "vah-YOH-mer"),
])
def test_stress_follows_the_accents(word, expected):
    assert phonetic(word) == expected


@pytest.mark.parametrize("word, expected", [
    # Endings that always, or never, have the stress; dehi and telisha do not show it.
    ("דֹרֹֽתֵיכֶם֒", "doh-roh-tey-KHEM"),
    ("וְעַמּוּדֵיהֶם֩", "veh-ah-moo-dey-HEM"),
    ("יִ֭קְטְלֵנִי", "yik-teh-LEH-nee"),
    ("יַ֭עֲנֵהוּ", "yah-ah-NEH-hoo"),
    ("עָ֭שׂוּנִי", "ah-SOO-nee"),
    ("הִ֭שְׁמִידוּ", "hish-MEE-doo"),
    ("לָ֭בַשְׁתִּי", "lah-VAHSH-tee"),
    ("אֲצַוֶּךָ֒", "ah-tsah-VEH-khah"),
    ("הַ֭פּוֹצֶה", "hah-poh-TSEH"),
    ("דַּבֶּרְךָ", "dah-ber-KHAH"),
    ("יָּ֭דַעְתָּ", "yah-DAH-tah"),
    ("סָ֭לִיתָ", "sah-LEE-tah"),
    ("וְאָמַרְתָּ֩", "veh-ah-mahr-TAH"),    # the consecutive perfect
    ("נָ֭מַסּוּ", "nah-MAH-soo"),
    ("וַ֠יַּמְצִאוּ", "vah-yahm-TSI-oo"),
    ("שָׁטוּ֩", "SHAH-too"),
    ("הַשַּׁבָּת֒", "hah-shah-BAHT"),
    ("תִּ֭כְרַעְנָה", "tikh-RAH-nah"),
    # Dictionary headwords carry no accents.
    ("רֶקַח", "REH-kahḥ"),
    ("שֶׁסַע", "SHEH-sah"),
    ("שַׁחַר", "SHAH-ḥahr"),
    ("שַׁיִת", "SHAH-yit"),
    ("חֶלְקַי", "ḥel-KAI"),                 # closed first syllable: not a segolate
    ("חַתְחַת", "ḥaht-ḤAHT"),
    ("טַבָּח", "tah-BAHḤ"),
    ("בָּעַר", "bah-AHR"),
    ("פָּעַל", "pah-AHL"),
    ("קָדַשׁ", "kah-DAHSH"),
    ("מַתַּת", "mah-TAHT"),
])
def test_stress_of_words_without_accents(word, expected):
    assert phonetic(word) == expected


def test_an_accent_before_maqaf_is_not_the_stress():
    assert phonetic("אַ֥שְֽׁרֵי־") == "ahsh-REY-"
    assert phonetic("אֲֽשֶׁר־") == "ah-SHER-"


def test_meteg_does_not_hide_a_word_from_the_stress_lexicon():
    assert phonetic("אֱלֹהִים֙") == phonetic("אֱלֹֽהִים֙")


@pytest.mark.parametrize("word, expected", [
    ("וְכָ֥ל", "wǝḵāl"),                   # Isa 40:12 "and measured"
    ("הָרְשָׁעִ֑ים", "hārǝšāʿîm"),        # the article's qamats is long
    ("אָ֑רְצָה", "ʾārṣāh"),                # stressed, so its syllable is closed
    ("אָֽרְצָה", "ʾārṣāh"),                # silluq
    ("שָׁמָ֑עְתִּי", "šāmāʿtî"),
    ("יָֽלְדָ֔ה", "yālǝḏāh"),               # meteg away from the stress
    ("יָלְדָ֥ה", "yālǝḏāh"),               # a spirant follows, so the shewa is vocal
    ("יָדְךָ֖", "yāḏǝḵā"),
    ("לְבָבְךָ֖", "lǝḇāḇǝḵā"),
    ("יָם־", "yām-"),
    ("יָד־", "yāḏ-"),
    ("מִשְׂגָּב־", "miśgāḇ-"),
    ("בָּתִּ֖ים", "bāttîm"),
    ("אָמְרִ֣ין", "ʾāmǝrîn"),              # Aramaic participle
    ("וְהָ֣אֳנִיָּ֔ה", "wǝhāʾŏniyyāh"),       # the article before a hataf qamats
    ("בָּ֣מֳתֵי", "bāmŏṯê"),
    ("אָמְר֣וּ", "ʾāmǝrû"),
])
def test_qamats_gadol(word, expected):
    assert sbl(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("חָכְמָ֥ה", "ḥoḵmāh"),
    ("קָרְבָּנ֖וֹ", "qorbānô"),
    ("כָּל־", "kol-"),
    ("כָּֽל־", "kol-"),                    # kol before maqaf, whatever its meteg
    ("מִכָּל־", "mikkol-"),
    ("אֱמָר־", "ʾĕmor-"),
    ("יִשְׁמָר־", "yišmor-"),
    ("חָק־", "ḥoq-"),
    ("שְׁמָ֨ר־", "šǝmor-"),
    ("אֶֽעֱזָבְךָ֔", "ʾeʿĕzoḇḵā"),          # an o-imperfect before the suffix
    ("וְיָֽכָלְתָּ֖", "wǝyāḵoltā"),          # yāḵōl
    ("לְמָשְׁחָ֣ה", "lǝmošḥāh"),
    ("צָהֳרַ֥יִם", "ṣohŏrayim"),
    ("שָׁרָשָׁ֖יו", "šorāšāyw"),
    ("פָּֽעָלְךָ֙", "poʿolḵā"),
    ("יְחָנֵּ֥נוּ", "yǝḥonnēnû"),
    ("רָנּ֤וּ", "ronnû"),
    ("חָנּ֣וּנוּ", "ḥonnûnû"),
    ("בְעָזְּךָ֖", "ḇǝʿozzǝḵā"),
    ("הָגְל֥וּ", "hoḡlû"),                 # hophal
    ("מָשְׁכ֥וּ", "mošḵû"),                # imperative
    ("וְכָלְכְּל֔וּ", "wǝḵolkǝlû"),         # passive
    ("בְּאָ֨סְפְּךָ֔", "bǝʾospǝḵā"),        # its first accent is secondary
    ("נָכְר֔וֹ", "noḵrô"),
    ("תָּ֥שָׁב", "tāšoḇ"),                 # a jussive with its stress on the prefix
    ("לִשְׁאָל", "lišʾol"),                # written with a space for its maqaf
    ("וּמִכָּל־", "ûmikkol-"),
    ("וַיָּ֣קָם", "wayyāqom"),             # closed and unstressed
    ("וַיָּ֖מָת", "wayyāmoṯ"),
    ("וַיָּ֙שָׁב֙", "wayyāšoḇ"),
    ("חָנֵּ֣נִי", "ḥonnēnî"),
    ("קָדְשִֽׁי", "qoḏšî"),
    ("עָנְיִ֥י", "ʿonyî"),
    ("שָׁרְשָׁ֥ם", "šoršām"),
    ("כָּ֥ל", "kol"),                       # Ps 35:10, Prov 19:7: read kol even with an accent
])
def test_qamats_qatan(word, expected):
    assert sbl(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("וַיֹּאמְר֣וּ", "wayyōʾmǝrû"),        # a silent aleph does not close the syllable
    ("הָיְתָ֥ה", "hāyǝṯāh"),
    ("אֹיְבָ֖יו", "ʾōyǝḇāyw"),
    ("בְּרִֽיתְךָ֖", "bǝrîṯǝḵā"),
    ("הַיְּהוּדִ֔ים", "hayyǝhûḏîm"),
    ("הָ֣יְתָה", "hāyǝṯāh"),
    ("אָ֣כְלוּ", "ʾāḵǝlû"),
    ("יָ֣לְדָה", "yālǝḏāh"),
    ("נָ֣גְעָה", "nāḡǝʿāh"),
    ("יָ֣דְךָ", "yāḏǝḵā"),
    ("נָ֣תְנוּ", "nāṯǝnû"),                # the root's own nun
    ("גְּבֻלְךָ֖", "gǝḇulǝḵā"),
    ("יְשִֽׂמְךָ֣", "yǝśimǝḵā"),
    ("שִׁמְךָ֣", "šimḵā"),
    ("אֹיִבְךָ֖", "ʾōyiḇḵā"),
    ("בִּנְךָ֖", "binḵā"),
    ("אֲכָלָ֑תְהוּ", "ʾăḵālāṯhû"),
    ("לֵ֔כְןָ", "lēḵnā"),
    ("אַרְתַּחְשַׁ֖שְׂתְּא", "ʾartaḥšaśtʾ"),
    ("אֲנָ֑חְנוּ", "ʾănāḥnû"),              # -nû "we" is not the plural verb ending
    ("חֹ֣רְשֵׁי", "ḥōrǝšê"),                # stress drawn back
    ("קֵ֖דְמָה", "qēḏmāh"),                # stressed, so closed
    ("חֵ֥טְא", "ḥēṭʾ"),                    # nothing is read after the shewa
    ("שָׁ֥וְא", "šāwʾ"),
    ("יְבָרֶכְךָ֥", "yǝḇāreḵǝḵā"),
    ("לַ֖יְלָה", "laylāh"),                # still a diphthong
    ("וָלָֽיְלָה", "wālāylāh"),
    ("הַלָּ֑יְלָה", "hallāylāh"),
])
def test_vocal_shewa(word, expected):
    assert sbl(word) == expected


@pytest.mark.parametrize("word, expected", [
    ("אֵלָ֗יו", "eh-LAHV"),
    ("אֹיְבָ֖יו", "oh-yeh-VAHV"),
    ("אֹיְבַ֣י", "oh-yeh-VAI"),
    ("אֲדֹנָ֥י", "ah-doh-NAI"),
    ("חַטֹּ֥אות", "ḥah-TOHT"),
    ("וּשְׂמֹֽאול", "oo-seh-MOHL"),
    ("מִגְרָשֶׁ֑הָ", "mig-rah-SHEH-hah"),
    ("הִ֑וא", "HEE"),
    ("וְעָלֵ֥הוּ", "veh-ah-LEH-hoo"),       # an open syllable takes "eh", also before a vav vowel
    ("יִשָּׂשכָ֖ר", "yi-sah-KHAHR"),
])
def test_silent_letters_in_phonetic(word, expected):
    assert phonetic(word) == expected


def test_silent_letters_in_the_other_schemes():
    assert sbl("אֵלָ֗יו") == "ʾēlāyw"
    assert simple("אֵלָ֗יו") == "elav"
    assert sbl("חַטֹּ֥אות") == "ḥaṭṭōʾṯ"
    assert sbl("הִ֑וא") == "hîʾ"
    assert simple("הִ֑וא") == "hi"
    assert sbl("יִשָּׂשכָ֖ר") == "yiśśāḵār"


# A silent shewa closes its syllable also before an aleph or ayin, which Phonetic writes as nothing.
@pytest.mark.parametrize("word, phonetic", [
    ("מַלְאַ֥ךְ", "mahl-AHKH"),
    ("יִשְׁאַ֖ל", "yish-AHL"),
    ("מִשְׁעֶ֖נֶת", "mish-EH-net"),
    ("מִשְׁעֶנֶת֩", "mish-EH-net"),        # the word list gives the stress of a word whose accents do not
    ("קִרְא֖וּ", "kir-OO"),
    ("צִבְא֖וֹת", "tsiv-OHT"),
    ("שָׁל֖וֹם", "shah-LOHM"),
])
def test_silent_shewa_closes_a_syllable_before_a_silent_letter(word, phonetic):
    assert HebrewTransliterator().transliterate(word, HebrewScheme.PHONETIC) == phonetic


# A yod before a vav vowel opens a syllable; only a closing yod makes the "ai" diphthong.
@pytest.mark.parametrize("word, phonetic", [
    ("הָי֣וּ", "hah-YOO"),
    ("אֲרָי֖וֹת", "ah-rah-YOHT"),
    ("חִזָּי֑וֹן", "ḥi-zah-YOHN"),
    ("בַּיּ֣וֹם", "bah-YOHM"),
    ("וַיְהִ֥י", "vai-HEE"),
    ("לַ֣יְלָה", "LAI-lah"),
    ("אֵלָ֖יו", "eh-LAHV"),
])
def test_yod_before_a_vowel_letter_opens_the_syllable(word, phonetic):
    assert HebrewTransliterator().transliterate(word, HebrewScheme.PHONETIC) == phonetic


# Two vowels on one letter: the Decalogue's two readings (Exod 20:4), and a holam that belongs to the letter before (Isa
# 49:23).
@pytest.mark.parametrize("word, sbl, phonetic", [
    ("מִתַָּ֑֜חַת", "mittaḥaṯ", "mi-TAH-ḥaht"),
    ("קוָֹֽי", "qōwāy", "koh-VAI"),
    ("אָהְָל֑וֹ", "ʾohŏlô", "oh-hoh-LOH"),    # a hataf typed as its two parts (Gen 9:21)
])
def test_two_vowels_on_one_letter(word, sbl, phonetic):
    assert HebrewTransliterator().transliterate(word, HebrewScheme.SBL) == sbl
    assert HebrewTransliterator().transliterate(word, HebrewScheme.PHONETIC) == phonetic


@pytest.mark.parametrize("word, sbl, phonetic", [
    # A paseq after a word is not part of it, so the word list still finds the word.
    ("אָנִיָּ֣ה׀", "ʾoniyyāh", None),
    ("בָּתֵּ֨ימוֹ׀", "bāttêmô", None),
    # Of two shewas together the first is silent, whatever the vowel before it.
    ("בֵּלְטְשַׁאצַּ֑ר", "bēlṭǝšaʾṣṣar", None),
    ("קֹ֭שְׁטְ", "qōšṭ", None),
    ("בִיְזְרְעֶ֗אל", "ḇiyzǝrǝʿeʾl", None),  # the second of three is vocal
    # The ending -nâ of "you/they (feminine)" follows a closed syllable, also when no accent marks its stress.
    ("תָּ֭גֵלְנָה", "tāḡēlnāh", None),
    ("תָּקִ֙ימְנָה֙", "tāqîmnāh", None),
    # A vowel under a word's first vav that already has a dagesh is a slip for ûqǝrāʾ.
    ("וִּקְרָ֤א", "ûqǝrāʾ", None),
    ("הַבְּרָב־", "habbǝroḇ-", None),
    ("עָז־", "ʿoz-", None),
    ("עָ֔ז", "ʿāz", None),
    ("עָזְבָ֥ה", "ʿozḇāh", None),
    ("בָּשְׂמַ֥ת", "bāśǝmaṯ", None),
    # Stress: -ût is final though -û after a long i is not; a letter doubled after the article opens no helping vowel.
    ("כְּ֭סִילוּת", None, "keh-see-LOOT"),
    ("הִמְלִ֣יכוּ", None, "him-LEE-khoo"),
    ("הַֽחַיִּים", None, "hah-ḥah-YEEM"),
    ("וְיֶתֶר֙", None, "veh-YEH-ter"),
    ("שׁ֚וּבָה", None, "SHOO-vah"),
    ("וּמִחוּצָה֩", None, "oo-mi-ḤOO-tsah"),
    ("פִּ֭רְיָמוֹ", None, "pir-YAH-moh"),
])
def test_what_the_answer_key_still_showed(word, sbl, phonetic):
    for scheme, expected in ((HebrewScheme.SBL, sbl), (HebrewScheme.PHONETIC, phonetic)):
        if expected:
            assert HebrewTransliterator().transliterate(word, scheme) == expected


# Dictionary headwords have no accents, so their endings decide. Strong's own pronunciations give the stress.
@pytest.mark.parametrize("word, phonetic", [
    ("אַתּוּק", "ah-TOOK"),            # a word that only contains û
    ("יַלְדוּת", "yahl-DOOT"),
    ("אַדְמֹנִי", "ahd-moh-NEE"),        # clan names and adjectives in -nî, not "me"
    ("שִׁילוֹנִי", "shee-loh-NEE"),
    ("תֵּימָנִי", "tey-mah-NEE"),
    ("רְאוּבֵנִי", "reh-oo-veh-NEE"),
    ("כְּנַעַנִי", "keh-nah-ah-NEE"),
    ("שְׁלָחַנִי", "sheh-lah-ḤAH-nee"),
    ("אַשְׁנָה", "ahsh-NAH"),            # not a feminine -nâ
    ("תִּקְרַבְנָה", "tik-RAHV-nah"),
    ("פֹּעַל", "POH-ahl"),               # segolates with a guttural
    ("טֵפַח", "TEH-fahḥ"),
    ("יֵדַע", "yeh-DAH"),
])
def test_headword_stress(word, phonetic):
    assert HebrewTransliterator().transliterate(word, HebrewScheme.PHONETIC) == phonetic


# Jerusalem is written without the yod that is read in it. Some texts put a combining grapheme joiner between its vowels.
@pytest.mark.parametrize("word, sbl, phonetic", [
    ("יְרֽוּשָׁלִַ֗ם", "yǝrûšālaim", "yeh-roo-shah-LAH-yim"),
    ("יְרוּשָׁלַ\u034fִם", "yǝrûšālaim", "yeh-roo-shah-LAH-yim"),
    ("יְרוּשָׁלְַ֣מָה", "yǝrûšālaymāh", "yeh-roo-shah-LAI-mah"),
])
def test_jerusalem(word, sbl, phonetic):
    assert HebrewTransliterator().transliterate(word, HebrewScheme.SBL) == sbl
    assert HebrewTransliterator().transliterate(word, HebrewScheme.PHONETIC) == phonetic


@pytest.mark.parametrize("word, sbl, phonetic", [
    # Meteg marks the long i of the verbs whose root begins with yod: "they feared, inherited", not "they saw".
    ("וַיִּֽרְאוּ֙", "wayyirǝʾû", None),
    ("יִֽרְשׁ֕וּ", "yirǝšû", None),
    ("וַיִּרְא֖וּ", "wayyirʾû", None),
    ("יִֽהְי֖וּ", "yihyû", None),
    # "She" verbs whose stress is drawn back keep their vocal shewa; a noun's stressed syllable is closed.
    ("קָ֣פְצָה", "qāp̄ǝṣāh", None),
    ("אָ֣זְלַת", "ʾāzǝlaṯ", None),
    ("מֹ֣שְׁלָה", "mōšǝlāh", None),
    ("אָ֑רְצָה", "ʾārṣāh", None),
    # A long u or i written short.
    ("לֻֽלְאֹ֣ת", "lulǝʾōṯ", None),
    ("וּפִ֣נְחָ֔ס", "ûp̄inǝḥās", None),
    # Yetiv is only written on a word whose first syllable has the stress.
    ("קֵ֚דְמָה", "qēḏmāh", "KED-mah"),
    ("בֹּ֚שְׁנוּ", "bōšnû", "BOHSH-noo"),
    ("כִּ֚י", None, "KEE"),
    ("הַעֵ֙לְנִי֙", "haʿēlnî", "hah-EL-nee"),
])
def test_same_text_as_the_key(word, sbl, phonetic):
    for scheme, expected in ((HebrewScheme.SBL, sbl), (HebrewScheme.PHONETIC, phonetic)):
        if expected:
            assert HebrewTransliterator().transliterate(word, scheme) == expected


# The same letters and points stressed on the last syllable are another word, with a short o: "guard!", "being full".
@pytest.mark.parametrize("word, sbl", [
    ("שָׁמְרָ֣ה", "šomrāh"), ("שָׁ֤מְרָה", "šāmǝrāh"), ("שָׂבְעָ֔ה", "śoḇʿāh"), ("שָׂ֣בְעָה", "śāḇǝʿāh"), ("וְשֹׁ֣כְנֵי", "wǝšōḵǝnê"),
])
def test_stress_tells_she_verbs_from_short_o_words(word, sbl):
    assert HebrewTransliterator().transliterate(word, HebrewScheme.SBL) == sbl


def test_a_word_does_not_see_the_letters_of_the_word_before_it():
    for scheme in HebrewScheme:
        heb = HebrewTransliterator()
        assert heb.transliterate("הוא ואני", scheme) == " ".join(heb.transliterate(w, scheme) for w in ("הוא", "ואני"))
        # The vowel that ends a word does not double the letter that begins the next.
        assert heb.transliterate("נֹחַ בֵּן", scheme) == " ".join(heb.transliterate(w, scheme) for w in ("נֹחַ", "בֵּן"))
        assert heb.transliterate("בָּא וַיֹּאמֶר", scheme) == " ".join(heb.transliterate(w, scheme) for w in ("בָּא", "וַיֹּאמֶר"))


@pytest.mark.parametrize("word, sbl", [
    ("בְעָזְּךָ", "ḇǝʿozzǝḵā"), ("בְעָזְּךָ֖", "ḇǝʿozzǝḵā"), ("עָזִּי", "ʿozzî"), ("חָנֵּנִי", "ḥonnēnî"), ("יַמִּים", "yammîm"),
])
def test_a_short_o_before_a_doubled_letter_does_not_need_an_accent(word, sbl):
    assert HebrewTransliterator().transliterate(word, HebrewScheme.SBL) == sbl


# The explicit qamats qatan sign (U+05C7) is a vowel like the others: an aleph with it is read, and a letter with dagesh
# after it is doubled.
@pytest.mark.parametrize("word, sbl, simple, phonetic", [
    ("וְאׇכְלָה", "wǝʾoḵlāh", "veokhlah", "veh-ohkh-LAH"),
    ("לְאׇהֳלוֹ", "lǝʾohŏlô", "leoholo", "leh-oh-hoh-LOH"),
    ("חׇגֵּנוּ", "ḥoggēnû", "ḥoggenu", "ḥoh-GEH-noo"),
])
def test_explicit_qamats_qatan_is_a_vowel(word, sbl, simple, phonetic):
    heb = HebrewTransliterator()
    assert [heb.transliterate(word, scheme) for scheme in (HebrewScheme.SBL, HebrewScheme.SIMPLE, HebrewScheme.PHONETIC)] \
        == [sbl, simple, phonetic]
