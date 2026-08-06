#!/usr/bin/env python3
import hashlib
import json
import os
import re
import shutil
import subprocess
import unicodedata
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES_ROOT = REPO_ROOT / "examples" / "gen1_jhn1"
SWORD_PATH = REPO_ROOT / "tools" / "sword_modules"

KJV_BOOKS = {"GEN": "Genesis", "JHN": "John"}

# English function words used to separate content words in KJV chunks.
STOPWORDS = {
    "a", "an", "and", "as", "at", "be", "by", "for", "from", "in", "into",
    "nor", "of", "on", "or", "so", "that", "the", "to", "unto", "upon",
    "with", "within", "without", "not", "no", "but", "it", "its", "his",
    "her", "their", "our", "my", "thy", "your", "our", "ye", "you", "we",
    "us", "i", "me", "them", "him", "they", "he", "she", "this", "these",
    "those", "there", "then", "when", "which", "who", "whom", "whose",
    "shall", "will", "would", "should", "may", "might", "must", "do", "did",
    "let", "all", "every", "both", "each", "forth", "out", "up", "down",
    "away", "even", "also", "only", "yet", "among", "between", "under",
    "over", "along", "about", "through", "before", "after", "because",
}

# OSHB prefix morpheme codes -> preferred English function words.
# Codes follow the OSHB morphology convention: b=preposition beth,
# c=conjunction waw, d=definite article he, k=preposition kaph,
# l=preposition lamed, m=preposition mem.
FUNCTION_LEXICON = {
    "c": ["and"],
    "d": ["the"],
    "b": ["in", "with", "at", "on", "among", "by", "within", "against"],
    "l": ["to", "for"],
    "k": ["as", "like", "according"],
    "m": ["from", "of"],
}

# Strong's numbers for Hebrew roots that never carry an English correspondence
# in the KJV; they receive a NONE alignment. H853 is the accusative marker
# אֵת, which KJV leaves untranslated (CrossWire glues it onto a neighboring
# chunk word, which would otherwise steal an English word from its real
# source morpheme).
FUNCTION_STRONGS = {"H853"}

# MorphGNT lemma -> Strong's number overrides. The strongs-dictionary-xml
# headwords use different spellings than the MorphGNT dictionary forms for a
# small set of John 1 lemmas, so the de-accented join cannot resolve them:
#   Μωϋσῆς (MorphGNT) vs Μωσεύς (G3475) — inner-nun spelling
#   Ναζαρέτ (MorphGNT) vs Ναζαρέθ (G3478) — final tau vs theta
#   οἶδα (MorphGNT)    vs εἴδω   (G1492) — perfect paradigm head
# The strip-deaccent keys below are the lookup keys used at build time.
MORPHGNT_STRONGS_OVERRIDES = {
    "μωυσης": "G3475",
    "ναζαρετ": "G3478",
    "οιδα": "G1492",
    "ου": "G3756",
    "τις": "G5100",
}

# Strong's numbers for Hebrew numeral roots. Words whose root lemma carries
# one of these are tokenized with token_type = "number".
NUMERAL_STRONGS = {
    259, 8145, 7992, 7243, 2549, 8345,  # one, second..sixth (Gen 1 ordinals)
    8147, 7969, 702, 2568, 8337, 7651, 8083, 8672, 6235,  # two..ten (cardinals)
}

# Small map for common KJV irregular verb forms. English lemmas are otherwise
# surface-form (lowercased) because no English lexical resource is provided.
IRREGULAR_ENGLISH = {
    "was": "be", "were": "be", "art": "be", "am": "be", "is": "be", "are": "be",
    "beest": "be",
    "said": "say", "saith": "say", "sayest": "say",
    "went": "go", "goest": "go", "goeth": "go",
    "hath": "have", "hast": "have", "had": "have",
    "doth": "do", "did": "do", "doest": "do", "doeth": "do",
    "made": "make", "maketh": "make", "makest": "make",
    "saw": "see", "seen": "see", "seest": "see",
}

_STRONGS_CACHE = {}
_STRONGS_GREEK_CACHE = {}


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def diatheke(module: str, key: str, fmt: str = "plain") -> str:
    env = os.environ.copy()
    env["SWORD_PATH"] = str(SWORD_PATH)
    cmd = ["diatheke", "-b", module]
    if fmt != "plain":
        cmd += ["-f", fmt]
    cmd += ["-k", key]
    return subprocess.check_output(cmd, env=env, text=True)


def normalize_transliteration(value: str) -> str:
    value = value.lower()
    value = re.sub(r"[^a-z0-9._-]", "", value)
    return value or "x"


def cached_strongs(number: int):
    if number not in _STRONGS_CACHE:
        _STRONGS_CACHE[number] = parse_strongs_hebrew(number)
    return _STRONGS_CACHE[number]


_STRONGS_GREEK_XML = None


def load_strongs_greek_xml():
    """Load strongs-dictionary-xml (CC0) once; return {int strongs: entry}."""
    global _STRONGS_GREEK_XML
    if _STRONGS_GREEK_XML is None:
        path = (
            REPO_ROOT / "source_texts" / "strongs-dictionary-xml" / "strongsgreek.xml"
        )
        root = ET.parse(path).getroot()
        _STRONGS_GREEK_XML = {}
        for entry in root.findall(".//entry"):
            num = int(entry.get("strongs"))
            greek = entry.find("greek")
            kjv_def = entry.find("kjv_def")
            if greek is not None and kjv_def is not None and kjv_def.text:
                _STRONGS_GREEK_XML[num] = {
                    "unicode": greek.get("unicode"),
                    "translit": greek.get("translit"),
                    "kjv_def": kjv_def.text,
                }
    return _STRONGS_GREEK_XML


def parse_strongs_greek(number: int):
    """Parse one Greek Strong's entry from strongs-dictionary-xml (CC0).

    The XML gloss format is the same ':--' list used by the Hebrew SWORD
    module, so the gloss splitting helpers are reused. A leading '+'
    marker (cross-reference to another entry) is stripped like the 'x' one.
    """
    xml = load_strongs_greek_xml()
    entry = xml.get(number)
    if not entry:
        return None, [], [], []

    translit = normalize_transliteration(entry["translit"] or "")
    raw_glosses = []
    gloss_normalized = []
    expanded_glosses = []

    gloss_part = entry["kjv_def"]
    if ":--" in gloss_part:
        gloss_part = gloss_part.split(":--", 1)[1]
        gloss_part = gloss_part.split(".")[0]
        gloss_part = gloss_part.strip()
        if gloss_part:
            gloss_part = re.sub(r"^[^A-Za-z]+", "", gloss_part)
            for token in split_strongs_glosses(gloss_part):
                token = token.strip()
                if not token:
                    continue
                raw_clean = token.lower()
                raw_clean = re.sub(r"^x\s+", "", raw_clean)
                raw_clean = re.sub(r"^\+\s*", "", raw_clean)
                raw_clean = re.sub(r"\s+", " ", raw_clean).strip()
                if raw_clean:
                    raw_glosses.append(raw_clean)
                normalized = normalize_strongs_gloss(token)
                normalized = re.sub(r"^\+\s*", "", normalized)
                normalized = normalized.lower()
                if normalized and normalized not in gloss_normalized:
                    gloss_normalized.append(normalized)
                for e in expand_strongs_gloss(token):
                    e = e.lower()
                    e = re.sub(r"^x\s*", "", e)
                    e = re.sub(r"^\+\s*", "", e)
                    e = e.strip()
                    if e and e not in expanded_glosses:
                        expanded_glosses.append(e)

    return translit, raw_glosses, gloss_normalized, expanded_glosses


def cached_strongs_greek(number: int):
    if number not in _STRONGS_GREEK_CACHE:
        _STRONGS_GREEK_CACHE[number] = parse_strongs_greek(number)
    return _STRONGS_GREEK_CACHE[number]


def strongs_lookup(strong_id: str):
    """Route a prefixed Strong's id ('H7225' / 'G3056') to its parser."""
    number = int(strong_id[1:])
    if strong_id.startswith("G"):
        return cached_strongs_greek(number)
    return cached_strongs(number)


def deaccent(value: str) -> str:
    """Strip polytonic accent marks and canonize apostrophes for joining."""
    value = unicodedata.normalize("NFC", value)
    value = value.replace("\u02bc", "'").replace("\u2019", "'")
    value = unicodedata.normalize("NFD", value)
    return "".join(ch for ch in value if not unicodedata.combining(ch)).lower()


def parse_strongs_hebrew(number: int):
    text = diatheke("StrongsHebrew", str(number))
    translit = None
    m = re.search(r"\b" + str(number) + r"\s+(['A-Za-z][A-Za-z'\\-]*)", text)
    if m:
        translit = m.group(1)

    raw_glosses = []
    gloss_normalized = []
    expanded_glosses = []

    if ":--" in text:
        gloss_part = text.split(":--", 1)[1]
        gloss_part = gloss_part.split(".")[0]
        gloss_part = gloss_part.strip()
        if gloss_part:
            gloss_part = re.sub(r"^[^A-Za-z]+", "", gloss_part)

            raw_tokens = split_strongs_glosses(gloss_part)
            for token in raw_tokens:
                token = token.strip()
                if not token:
                    continue

                raw_clean = token.lower()
                raw_clean = re.sub(r"^x\s+", "", raw_clean)
                raw_clean = re.sub(r"\s+", " ", raw_clean)
                raw_clean = raw_clean.strip()
                if raw_clean:
                    raw_glosses.append(raw_clean)

                normalized = normalize_strongs_gloss(token)
                if normalized and normalized not in gloss_normalized:
                    gloss_normalized.append(normalized)

                expanded = expand_strongs_gloss(token)
                for e in expanded:
                    e = e.lower()
                    e = re.sub(r"^x\s*", "", e)
                    e = e.strip()
                    if e and len(e) > 1 and e not in expanded_glosses:
                        expanded_glosses.append(e)

    if translit:
        translit = normalize_transliteration(translit)
    return translit, raw_glosses, gloss_normalized, expanded_glosses


def split_strongs_glosses(text: str) -> list:
    """Split Strong's gloss string into top-level tokens, respecting parentheses."""
    result = []
    current = []
    depth = 0

    for char in text:
        if char == '(':
            depth += 1
            current.append(char)
        elif char == ')':
            depth -= 1
            current.append(char)
        elif char == ',' and depth == 0:
            if current:
                result.append(''.join(current))
                current = []
        else:
            current.append(char)

    if current:
        result.append(''.join(current))

    return result


def normalize_strongs_gloss(token: str) -> str:
    """Normalize a raw gloss token by removing parenthetical variants."""
    token = token.strip()
    if not token:
        return ""

    token = re.sub(r"^x\s*", "", token, flags=re.IGNORECASE)

    if "(" not in token:
        return token.strip()

    match = re.match(r"^([^(]+)", token)
    if match:
        base = match.group(1).strip()
        return base

    return token.strip()


def expand_strongs_gloss(token: str) -> list:
    """Expand Strong's parenthetical forms algorithmically."""
    token = token.strip()
    if not token:
        return []

    token = re.sub(r"^x\s*", "", token, flags=re.IGNORECASE)

    if "(" not in token:
        return [token.strip()]

    match = re.match(r"^([^(]+)\(([^)]+)\)", token)
    if not match:
        return [token.strip()]

    base = match.group(1).strip()
    base = base.rstrip("-")
    variants = match.group(2)

    if not base:
        return []

    result = [base]
    parts = re.split(r"[,;]", variants)
    for part in parts:
        part = part.strip()
        if not part:
            continue
        part = re.sub(r"^x\s*", "", part, flags=re.IGNORECASE)
        part = part.strip("-")
        part = part.strip()
        if part:
            combined = f"{base}-{part}"
            result.append(combined)

    return result


def transliterate_hebrew(surface: str) -> str:
    # Remove Hebrew vowel points and cantillation marks.
    stripped = "".join(ch for ch in surface if not is_hebrew_mark(ch))
    mapping = {
        "א": "a", "ב": "b", "ג": "g", "ד": "d", "ה": "h", "ו": "v",
        "ז": "z", "ח": "ch", "ט": "t", "י": "y", "כ": "k", "ך": "k",
        "ל": "l", "מ": "m", "ם": "m", "נ": "n", "ן": "n", "ס": "s",
        "ע": "a", "פ": "p", "ף": "p", "צ": "ts", "ץ": "ts", "ק": "q",
        "ר": "r", "ש": "sh", "ת": "t",
    }
    out = []
    for ch in stripped:
        out.append(mapping.get(ch, ""))
    return normalize_transliteration("".join(out))


def is_hebrew_mark(ch: str) -> bool:
    code = ord(ch)
    return 0x0591 <= code <= 0x05BD or code == 0x05BF or 0x05C1 <= code <= 0x05C7


def build_verse_text(words: list, text_id: str) -> list:
    """Build verse_text entries from words, grouped by verse_id."""
    verses = {}
    for w in words:
        vid = w["verse_id"]
        if vid not in verses:
            verses[vid] = []
        verses[vid].append(w["surface"])

    result = []
    for verse_id in sorted(verses.keys(), key=lambda x: tuple(map(int, x.split(".")[1:]))):
        result.append({
            "verse_id": verse_id,
            "text_id": text_id,
            "text": " ".join(verses[verse_id])
        })
    return result


def strip_cantillation(surface: str) -> str:
    return "".join(ch for ch in surface if not (0x0591 <= ord(ch) <= 0x05AF))


def parse_oshb_genesis():
    path = REPO_ROOT / "source_texts" / "oshb" / "xml-extracted" / "Gen.xml"
    root = ET.parse(path).getroot()
    ns = {"osis": "http://www.bibletechnologies.net/2003/OSIS/namespace"}

    words = []
    morphemes = []
    tokens = []
    lemmas = {}
    strongs_entries = {}
    lemma_key_counts = {}
    lemma_key_to_id = {}

    verses = root.findall('.//osis:verse[@osisID]', ns)
    for verse in verses:
        osis_id = verse.attrib.get("osisID")
        if not osis_id or not osis_id.startswith("Gen.1."):
            continue
        verse_num = int(osis_id.split(".")[2])
        verse_id = f"GEN.1.{verse_num}"

        word_pos = 1
        morph_pos = 1
        token_pos = 1

        for child in verse:
            if child.tag.endswith("}seg"):
                seg_type = child.attrib.get("type", "")
                surface = (child.text or "").strip()
                if not surface:
                    continue
                if seg_type == "x-sof-pasuq":
                    tokens.append({
                        "token_id": f"{verse_id}.wlc.t{token_pos}",
                        "verse_id": verse_id,
                        "text_id": "wlc",
                        "position": token_pos,
                        "surface": surface,
                        "token_type": "punctuation",
                        "lemma_id": None,
                        "word_id": None,
                        "morpheme_id": None,
                    })
                    token_pos += 1
                elif seg_type in ("x-maqqef", "x-paseq", "x-pe", "x-samekh"):
                    tokens.append({
                        "token_id": f"{verse_id}.wlc.t{token_pos}",
                        "verse_id": verse_id,
                        "text_id": "wlc",
                        "position": token_pos,
                        "surface": surface,
                        "token_type": "marker",
                        "lemma_id": None,
                        "word_id": None,
                        "morpheme_id": None,
                    })
                    token_pos += 1
                continue

            if not child.tag.endswith("}w"):
                continue

            w = child
            raw_surface = "".join(w.itertext())
            word_surface = raw_surface.replace("/", "")
            word_id = f"{verse_id}.wlc.w{word_pos}"
            words.append(
                {
                    "word_id": word_id,
                    "verse_id": verse_id,
                    "text_id": "wlc",
                    "position": word_pos,
                    "surface": word_surface,
                    "normalized": None,
                }
            )

            lemma_attr = w.attrib.get("lemma", "")
            surface_parts = raw_surface.split("/")
            lemma_parts = lemma_attr.split("/") if lemma_attr else [""]
            if len(lemma_parts) < len(surface_parts):
                lemma_parts.extend([""] * (len(surface_parts) - len(lemma_parts)))
            elif len(lemma_parts) > len(surface_parts):
                head = lemma_parts[: len(surface_parts) - 1]
                tail = "/".join(lemma_parts[len(surface_parts) - 1:])
                lemma_parts = head + [tail]

            word_morpheme_ids = []
            word_is_number = False

            for idx, segment in enumerate(surface_parts):
                lemma_component = lemma_parts[idx].strip()
                strongs_id = None
                translit = None

                digits = "".join(re.findall(r"\d+", lemma_component))
                if digits:
                    strongs_id = f"H{int(digits)}"
                    if int(digits) in NUMERAL_STRONGS:
                        word_is_number = True
                    translit, raw_glosses, gloss_normalized, expanded_glosses = cached_strongs(int(digits))
                    if not translit:
                        translit = transliterate_hebrew(segment)
                else:
                    base = lemma_component or transliterate_hebrew(segment)
                    translit = normalize_transliteration(base)
                    raw_glosses = []
                    gloss_normalized = []
                    expanded_glosses = []

                if not translit:
                    translit = transliterate_hebrew(segment)

                lemma_surface = strip_cantillation(segment)
                lemma_id_base = f"lemma.heb.{translit}"
                if strongs_id:
                    lemma_id_base = f"{lemma_id_base}.{strongs_id}"

                lemma_key = (lemma_surface, translit, strongs_id)
                if lemma_key in lemma_key_to_id:
                    lemma_id = lemma_key_to_id[lemma_key]
                else:
                    count = lemma_key_counts.get(lemma_id_base, 0)
                    lemma_key_counts[lemma_id_base] = count + 1
                    lemma_id = lemma_id_base if count == 0 else f"{lemma_id_base}.{count+1}"
                    lemma_key_to_id[lemma_key] = lemma_id

                if lemma_id not in lemmas:
                    gloss_detail = {
                        "source": "strongs",
                        "raw": raw_glosses,
                        "expanded": expanded_glosses,
                    } if raw_glosses else None
                    lemmas[lemma_id] = {
                        "lemma_id": lemma_id,
                        "language_id": "heb",
                        "surface": lemma_surface,
                        "transliteration": translit,
                        "gloss": gloss_normalized,
                        "gloss_detail": gloss_detail,
                        "strongs_id": strongs_id,
                    }

                if strongs_id and strongs_id not in strongs_entries:
                    gloss_detail = {
                        "source": "strongs",
                        "raw": raw_glosses,
                        "expanded": expanded_glosses,
                    } if raw_glosses else None
                    strongs_entries[strongs_id] = {
                        "strongs_id": strongs_id,
                        "language_id": "heb",
                        "lemma": lemma_surface,
                        "gloss": gloss_normalized,
                        "gloss_detail": gloss_detail,
                    }

                morpheme_id = f"{verse_id}.wlc.m{morph_pos}"
                morphemes.append(
                    {
                        "morpheme_id": morpheme_id,
                        "word_id": word_id,
                        "verse_id": verse_id,
                        "text_id": "wlc",
                        "position": morph_pos,
                        "position_in_word": idx + 1,
                        "surface": segment,
                        "lemma_id": lemma_id,
                        "type": None,
                        "pos": None,
                    }
                )
                word_morpheme_ids.append(morpheme_id)
                morph_pos += 1

                # Morpheme-only word tokens for prefix segments.
                if idx < len(surface_parts) - 1:
                    tokens.append({
                        "token_id": f"{verse_id}.wlc.t{token_pos}",
                        "verse_id": verse_id,
                        "text_id": "wlc",
                        "position": token_pos,
                        "surface": segment,
                        "token_type": "word",
                        "lemma_id": lemma_id,
                        "word_id": None,
                        "morpheme_id": morpheme_id,
                    })
                    token_pos += 1

            tokens.append({
                "token_id": f"{verse_id}.wlc.t{token_pos}",
                "verse_id": verse_id,
                "text_id": "wlc",
                "position": token_pos,
                "surface": word_surface,
                "token_type": "number" if word_is_number else "word",
                "lemma_id": None,
                "word_id": word_id,
                "morpheme_id": None,
            })
            token_pos += 1

            word_pos += 1

    return words, morphemes, tokens, list(lemmas.values()), list(strongs_entries.values())


def parse_morphgnt_john():
    """Parse the MorphGNT SBLGNT edition (Jn-morphgnt.txt, 7-column TSV) into
    words, morphemes, tokens, lemmas, and Greek Strong's entries.

    The text column carries the word plus any attached punctuation and text
    critical signs; the word column is clean. Punctuation is emitted as
    separate tokens around the word token, preserving reading order.

    Lemma -> Strong's numbers resolve through a strip-deaccent join against
    strongs-dictionary-xml (CC0), with MORPHGNT_STRONGS_OVERRIDES for the
    lemmas whose dictionary form differs from the lexicon headword.
    """
    path = REPO_ROOT / "source_texts" / "morphgnt" / "Jn-morphgnt.txt"
    xml = load_strongs_greek_xml()

    index = {}
    for num, entry in xml.items():
        index.setdefault(deaccent(entry["unicode"]), []).append(num)

    def resolve_strongs(lemma: str):
        key = deaccent(lemma)
        nums = index.get(key, [])
        if not nums:
            return MORPHGNT_STRONGS_OVERRIDES.get(key)
        if len(nums) == 1:
            return f"G{nums[0]}"
        exact = [
            n for n in nums
            if unicodedata.normalize("NFC", xml[n]["unicode"]).replace("\u02bc", "'")
            .replace("\u2019", "'") == unicodedata.normalize("NFC", lemma)
            .replace("\u02bc", "'").replace("\u2019", "'")
        ]
        if len(exact) == 1:
            return f"G{exact[0]}"
        return MORPHGNT_STRONGS_OVERRIDES.get(key)

    words = []
    morphemes = []
    tokens = []
    lemmas = {}
    strongs_entries = {}
    lemma_key_counts = {}
    lemma_key_to_id = {}

    verse_id = None
    word_pos = 0
    token_pos = 0

    with path.open(encoding="utf-8") as f:
        for line in f:
            parts = line.split()
            if len(parts) != 7 or not parts[0].startswith("0401"):
                continue
            ref, pos, parse, text, word, normalized, lemma = parts
            current_verse = f"JHN.1.{int(ref[4:6])}"
            if current_verse != verse_id:
                verse_id = current_verse
                word_pos = 0
                token_pos = 0

            word_pos += 1
            word_id = f"{verse_id}.sblgnt.w{word_pos}"
            words.append({
                "word_id": word_id,
                "verse_id": verse_id,
                "text_id": "sblgnt",
                "position": word_pos,
                "surface": word,
                "normalized": None,
            })

            gid = resolve_strongs(lemma)
            translit = None
            gloss_normalized = []
            raw_glosses = []
            expanded_glosses = []
            if gid:
                translit, raw_glosses, gloss_normalized, expanded_glosses = (
                    cached_strongs_greek(int(gid[1:]))
                )
            if not translit:
                translit = normalize_transliteration(deaccent(lemma))
                translit = translit or "x"

            lemma_id_base = f"lemma.grc.{translit}"
            if gid:
                lemma_id_base = f"{lemma_id_base}.{gid}"
            lemma_key = (lemma, translit, gid)
            if lemma_key in lemma_key_to_id:
                lemma_id = lemma_key_to_id[lemma_key]
            else:
                count = lemma_key_counts.get(lemma_id_base, 0)
                lemma_key_counts[lemma_id_base] = count + 1
                lemma_id = lemma_id_base if count == 0 else f"{lemma_id_base}.{count+1}"
                lemma_key_to_id[lemma_key] = lemma_id

            if lemma_id not in lemmas:
                lemmas[lemma_id] = {
                    "lemma_id": lemma_id,
                    "language_id": "grc",
                    "surface": lemma,
                    "transliteration": translit,
                    "gloss": gloss_normalized,
                    "gloss_detail": {
                        "source": "strongs-dictionary-xml",
                        "raw": raw_glosses,
                        "expanded": expanded_glosses,
                    } if raw_glosses else None,
                    "strongs_id": gid,
                }

            if gid and gid not in strongs_entries:
                strongs_entries[gid] = {
                    "strongs_id": gid,
                    "language_id": "grc",
                    "lemma": xml[int(gid[1:])]["unicode"],
                    "gloss": gloss_normalized,
                    "gloss_detail": {
                        "source": "strongs-dictionary-xml",
                        "raw": raw_glosses,
                        "expanded": expanded_glosses,
                    } if raw_glosses else None,
                }

            morpheme_id = f"{verse_id}.sblgnt.m{word_pos}"
            morphemes.append({
                "morpheme_id": morpheme_id,
                "word_id": word_id,
                "verse_id": verse_id,
                "text_id": "sblgnt",
                "position": word_pos,
                "position_in_word": 1,
                "surface": word,
                "lemma_id": lemma_id,
                "type": None,
                "pos": pos,
            })

            start = text.find(word)
            prefix = text[:start]
            suffix = text[start + len(word):]

            for ch in prefix:
                if ch.isspace():
                    continue
                token_pos += 1
                tokens.append({
                    "token_id": f"{verse_id}.sblgnt.t{token_pos}",
                    "verse_id": verse_id,
                    "text_id": "sblgnt",
                    "position": token_pos,
                    "surface": ch,
                    "token_type": "punctuation",
                    "lemma_id": None,
                    "word_id": None,
                    "morpheme_id": None,
                })

            token_pos += 1
            tokens.append({
                "token_id": f"{verse_id}.sblgnt.t{token_pos}",
                "verse_id": verse_id,
                "text_id": "sblgnt",
                "position": token_pos,
                "surface": word,
                "token_type": "word",
                "lemma_id": lemma_id,
                "word_id": word_id,
                "morpheme_id": morpheme_id,
            })

            for ch in suffix:
                if ch.isspace():
                    continue
                token_pos += 1
                tokens.append({
                    "token_id": f"{verse_id}.sblgnt.t{token_pos}",
                    "verse_id": verse_id,
                    "text_id": "sblgnt",
                    "position": token_pos,
                    "surface": ch,
                    "token_type": "punctuation",
                    "lemma_id": None,
                    "word_id": None,
                    "morpheme_id": None,
                })

    return words, morphemes, tokens, list(lemmas.values()), list(strongs_entries.values())


def tokenize_english(text: str):
    """Tokenize KJV text into (kind, surface, word_index) in reading order.

    Word tokens reuse the same surface split as words.json; non-letter
    characters become punctuation tokens.
    """
    tok_re = re.compile(r"([A-Za-z]+(?:'[A-Za-z]+)?)|([^A-Za-z])")
    tokens = []
    word_idx = 0
    for m in tok_re.finditer(text):
        if m.group(1):
            word_idx += 1
            tokens.append(("word", m.group(1), word_idx))
        else:
            ch = m.group(2)
            if not ch.isspace():
                tokens.append(("punct", ch, None))
    return tokens


def parse_kjv(book: str, chapter: int):
    key = f"{KJV_BOOKS[book]} {chapter}"
    text = diatheke("KJV", key)
    words = []
    tokens = []
    verse_texts = {}
    current_ref = None
    current_text = ""
    header_re = re.compile(r"^" + KJV_BOOKS[book] + r"\s+\d+:\d+:")

    def flush():
        nonlocal current_ref, current_text, words, tokens
        if not current_ref:
            return
        chap_str, verse_str = current_ref.split(":")
        verse_id = f"{book}.{int(chap_str)}.{int(verse_str)}"
        clean_text = re.sub(r"<[^>]+>", "", current_text)
        verse_texts[verse_id] = clean_text.strip()
        for idx, token in enumerate(
            re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", clean_text), 1
        ):
            words.append(
                {
                    "word_id": f"{verse_id}.kjv1769.w{idx}",
                    "verse_id": verse_id,
                    "text_id": "kjv1769",
                    "position": idx,
                    "surface": token,
                    "normalized": None,
                }
            )
        for tkind, surf, windex in tokenize_english(clean_text):
            tokens.append(
                {
                    "token_id": f"{verse_id}.kjv1769.t{len([t for t in tokens if t['verse_id'] == verse_id]) + 1}",
                    "verse_id": verse_id,
                    "text_id": "kjv1769",
                    "position": len([t for t in tokens if t["verse_id"] == verse_id]) + 1,
                    "surface": surf,
                    "token_type": "word" if tkind == "word" else "punctuation",
                    "lemma_id": None,
                    "word_id": f"{verse_id}.kjv1769.w{windex}" if windex else None,
                    "morpheme_id": None,
                }
            )
        current_ref = None
        current_text = ""

    for line in text.splitlines():
        line = line.strip()
        if not line or line == "(KJV)":
            continue
        if header_re.match(line):
            flush()
            head_match = re.match(
                r"^" + KJV_BOOKS[book] + r"\s+(\d+):(\d+):\s?(.*)$", line
            )
            if not head_match:
                continue
            current_ref = f"{head_match.group(1)}:{head_match.group(2)}"
            current_text = head_match.group(3)
            if not current_text:
                continue
        else:
            if current_ref:
                current_text = f"{current_text} {line}".strip()

    flush()
    return words, tokens, verse_texts


def clean_chunk_word(word: str) -> str:
    return re.sub(r"^[^A-Za-z']+|[^A-Za-z']+$", "", word)


def parse_kjv_raw(book: str, chapter: int):
    """Parse the KJV module's Raw output into per-verse word chunks with
    prefixed Strong's numbers ('H7225' / 'G3056')."""
    key = f"{KJV_BOOKS[book]} {chapter}"
    text = diatheke("KJV", key, fmt="Raw")
    header_re = re.compile(r"^" + KJV_BOOKS[book] + r"\s+\d+:\d+:")
    chunk_re = re.compile(r"<w\b[^>]*>(.*?)</w>")

    result = {}
    current_ref = None
    current_lines = []

    def flush():
        nonlocal current_ref, current_lines
        if not current_ref:
            return
        chap_str, verse_str = current_ref.split(":")
        verse_id = f"{book}.{int(chap_str)}.{int(verse_str)}"
        body = " ".join(current_lines)
        chunks = []
        for m in chunk_re.finditer(body):
            words = [clean_chunk_word(w) for w in m.group(1).split()]
            strongs = [f"{l}{int(n)}" for l, n in re.findall(r"strong:([HG])(\d+)", m.group(0))]
            if words:
                chunks.append({"words": [w for w in words if w], "strongs": strongs})
        result[verse_id] = chunks
        current_ref = None
        current_lines = []

    for line in text.splitlines():
        line = line.strip()
        if not line or line == "(KJV)":
            continue
        if header_re.match(line):
            flush()
            head_match = re.match(
                r"^" + KJV_BOOKS[book] + r"\s+(\d+):(\d+):\s?(.*)$", line
            )
            if not head_match:
                continue
            current_ref = f"{head_match.group(1)}:{head_match.group(2)}"
            current_lines = [head_match.group(3)] if head_match.group(3) else []
        else:
            if current_ref:
                current_lines.append(line)

    flush()
    return result


def stem_english(word: str) -> str:
    w = word.lower()
    if w.endswith("ies") and len(w) > 4:
        return w[:-3] + "y"
    for suf in ("ing", "eth", "est", "ed", "es", "s"):
        if w.endswith(suf) and len(w) > len(suf) + 1:
            w = w[: -len(suf)]
            break
    if w.endswith("e") and len(w) > 3:
        return w[:-1]
    return w


def gloss_match(content_words: list, strong_id: str):
    _, _, gloss_normalized, expanded = strongs_lookup(strong_id)
    tokens = expanded or gloss_normalized
    stems = [stem_english(t) for t in tokens]
    for w in content_words:
        ws = stem_english(w)
        if not ws:
            continue
        for st in stems:
            if not st:
                continue
            if st == ws or (len(st) >= 4 and len(ws) >= 4 and (st in ws or ws in st)):
                return w
    return None


def attribute_chunk(chunk: dict):
    """Attribute a chunk's Strong's numbers to individual English words.

    Returns (word -> [strong ids], cleaned chunk words).
    Single-strong chunks assign to the (single) content word, falling back to
    the last word. Multi-strong chunks assign via gloss matching, then to any
    leftover content words. Unmatched Strong's numbers are left unassigned.
    """
    clean = chunk["words"]
    strongs = chunk["strongs"]
    result = {}
    if not clean:
        return result, clean
    content = [w for w in clean if w.lower() not in STOPWORDS]
    if not content:
        content = clean

    if len(strongs) == 1:
        s = strongs[0]
        if len(content) == 1:
            target = content[0]
        elif len(content) > 1:
            target = gloss_match(content, s) or content[-1]
        else:
            target = clean[-1]
        if target:
            result[target] = [s]
    elif strongs:
        assigned = set()
        for s in strongs:
            t = gloss_match(content, s)
            if t:
                result.setdefault(t, []).append(s)
                assigned.add(s)
        for s in strongs:
            if s in assigned:
                continue
            target = next((w for w in content if w not in result), None)
            if target:
                result.setdefault(target, []).append(s)
    return result, clean


def english_lemma_surface(surface: str) -> str:
    w = surface.lower()
    return IRREGULAR_ENGLISH.get(w, w)


def build_english_lemmas(eng_words: list, attribution: dict):
    """English lemmas are surface-form lemmas with a small irregular map.
    Glosses are taken from the Strong's entry of the most frequently
    attributed Strong's number for the surface, when one exists."""
    lemma_by_base = {}
    lemmas = {}
    gloss_source = {}
    for w in eng_words:
        base = english_lemma_surface(w["surface"])
        gloss_source.setdefault(base, []).extend(attribution.get(w["surface"], []))
    for base, strongs in sorted(gloss_source.items()):
        lid = f"lemma.eng.{normalize_transliteration(base)}"
        gloss = []
        if strongs:
            most = min(
                strongs,
                key=lambda s: (-strongs.count(s), strongs.index(s)),
            )
            _, _, gloss_normalized, _ = strongs_lookup(most)
            gloss = gloss_normalized
        lemmas[lid] = {
            "lemma_id": lid,
            "language_id": "eng",
            "surface": base,
            "transliteration": normalize_transliteration(base),
            "gloss": gloss,
            "gloss_detail": None,
            "strongs_id": None,
        }
        lemma_by_base[base] = lid
    return list(lemmas.values()), lemma_by_base


def build_english_morphemes(eng_words: list, lemma_by_base: dict) -> list:
    morphemes = []
    for w in eng_words:
        base = english_lemma_surface(w["surface"])
        morphemes.append(
            {
                "morpheme_id": w["word_id"].rsplit(".", 1)[0] + ".m" + str(w["position"]),
                "word_id": w["word_id"],
                "verse_id": w["verse_id"],
                "text_id": "kjv1769",
                "position": w["position"],
                "position_in_word": 1,
                "surface": w["surface"],
                "lemma_id": lemma_by_base[base],
                "type": None,
                "pos": None,
            }
        )
    return morphemes


def build_alignments(heb_morphemes: list, eng_words: list, eng_morphemes: list,
                     heb_lemmas: dict, raw_chunks: dict) -> list:
    """Build Hebrew->English morpheme alignments for Genesis 1.

    Root morphemes are aligned to English words via Strong's number bridging
    (chunk attribution + gloss matching). Prefix morphemes use a function-word
    lexicon. Hebrew morphemes with no English correspondence receive a NONE
    alignment to their closest structural English morpheme. Records for a
    single Hebrew word are grouped into one alignment_group_id.
    """
    verse_ids = sorted({m["verse_id"] for m in heb_morphemes if m["verse_id"].startswith("GEN.")},
                       key=lambda x: tuple(map(int, x.split(".")[1:])))
    eng_by_verse = {}
    for w in eng_words:
        if w["verse_id"].startswith("GEN."):
            eng_by_verse.setdefault(w["verse_id"], []).append(w)
    eng_morph_by_verse = {}
    for em in eng_morphemes:
        if em["verse_id"].startswith("GEN."):
            eng_morph_by_verse.setdefault(em["verse_id"], []).append(em)
    heb_by_verse = {}
    for m in heb_morphemes:
        if m["verse_id"].startswith("GEN."):
            heb_by_verse.setdefault(m["verse_id"], []).append(m)

    records = []
    for verse_id in verse_ids:
        heb_morphs = sorted(heb_by_verse[verse_id], key=lambda m: m["position"])
        eng_ws = sorted(eng_by_verse.get(verse_id, []), key=lambda w: w["position"])
        eng_ms = sorted(eng_morph_by_verse.get(verse_id, []), key=lambda m: m["position"])
        chunks = raw_chunks.get(verse_id, [])

        attr = {}
        chunk_of = {}
        for chunk in chunks:
            chunk_attr, clean = attribute_chunk(chunk)
            for word, strongs in chunk_attr.items():
                attr.setdefault(word, []).extend(strongs)
            for cw in clean:
                chunk_of.setdefault(cw, clean)

        used = set()
        word_targets = {}

        def closest_unused(surface=None, cands=None, near=None):
            best = None
            for w in eng_ws:
                if w["word_id"] in used:
                    continue
                if surface is not None and w["surface"] != surface:
                    continue
                if cands is not None and w["surface"].lower() not in cands:
                    continue
                if near is None:
                    return w
                if best is None or (
                    abs(w["position"] - near["position"])
                    < abs(best["position"] - near["position"])
                ):
                    best = w
            return best

        # Phase 1: precompute every root's candidate English targets so that a
        # prefix morpheme (which precedes its root in position) can resolve its
        # function word against its own word's root target.
        for hm in heb_morphs:
            if not _is_root_morpheme(hm, heb_morphs):
                continue
            lemma = heb_lemmas.get(hm["lemma_id"], {})
            sid = lemma.get("strongs_id")
            if sid and sid not in FUNCTION_STRONGS:
                word_targets[hm["word_id"]] = [
                    w for w in eng_ws if sid in attr.get(w["surface"], [])
                ]

        verse_records = []
        for hm in heb_morphs:
            lemma = heb_lemmas.get(hm["lemma_id"], {})
            is_root = _is_root_morpheme(hm, heb_morphs)
            if is_root:
                sid = lemma.get("strongs_id")
                if sid in FUNCTION_STRONGS:
                    target = _closest_eng_morph(hm, heb_morphs, eng_ms)
                    verse_records.append({
                        "source_morpheme_id": hm["morpheme_id"],
                        "target_morpheme_id": target,
                        "word_id": hm["word_id"],
                        "alignment_type": "none",
                        "confidence": 0.7,
                    })
                elif sid:
                    cands = [
                        w for w in word_targets.get(hm["word_id"], [])
                        if w["word_id"] not in used
                    ]
                    uniq = {}
                    for w in cands:
                        uniq.setdefault(w["surface"], w)
                    best = None
                    for c in uniq.values():
                        if gloss_match([c["surface"]], sid):
                            best = c
                            break
                    if best is None and uniq:
                        best = next(iter(uniq.values()))
                    if best:
                        verse_records.append({
                            "source_morpheme_id": hm["morpheme_id"],
                            "target_morpheme_id": _eng_morph_id(best, eng_ms),
                            "word_id": hm["word_id"],
                            "alignment_type": "translation",
                            "confidence": 0.9,
                        })
                        used.add(best["word_id"])
                    else:
                        target = _closest_eng_morph(hm, heb_morphs, eng_ms)
                        verse_records.append({
                            "source_morpheme_id": hm["morpheme_id"],
                            "target_morpheme_id": target,
                            "word_id": hm["word_id"],
                            "alignment_type": "none",
                            "confidence": 0.7,
                        })
                else:
                    target = _closest_eng_morph(hm, heb_morphs, eng_ms)
                    verse_records.append({
                        "source_morpheme_id": hm["morpheme_id"],
                        "target_morpheme_id": target,
                        "word_id": hm["word_id"],
                        "alignment_type": "none",
                        "confidence": 0.7,
                    })
            else:
                code = lemma.get("transliteration", "")
                cands = FUNCTION_LEXICON.get(code)
                if not cands:
                    continue
                target_w = None
                for rt in word_targets.get(hm["word_id"], []):
                    for cw in chunk_of.get(rt["surface"], []):
                        if cw.lower() in cands:
                            target_w = closest_unused(surface=cw, near=rt)
                            if target_w:
                                break
                    if target_w:
                        break
                if not target_w:
                    target_w = closest_unused(cands=cands)
                if target_w:
                    verse_records.append({
                        "source_morpheme_id": hm["morpheme_id"],
                        "target_morpheme_id": _eng_morph_id(target_w, eng_ms),
                        "word_id": hm["word_id"],
                        "alignment_type": "translation",
                        "confidence": 0.85,
                    })
                    used.add(target_w["word_id"])

        # Group records belonging to the same Hebrew word, only when every
        # record in the word is a translation (a single translation
        # relationship). Words whose root has no English correspondence keep
        # their records ungrouped.
        counts = {}
        for r in verse_records:
            counts[r["word_id"]] = counts.get(r["word_id"], 0) + 1
        groups = {}
        seq = 0
        for r in verse_records:
            word_records = [x for x in verse_records if x["word_id"] == r["word_id"]]
            if len(word_records) >= 2 and all(
                x["alignment_type"] == "translation" for x in word_records
            ):
                gid = groups.get(r["word_id"])
                if gid is None:
                    seq += 1
                    gid = f"G{seq}"
                    groups[r["word_id"]] = gid
                r["alignment_group_id"] = gid
                r["confidence"] = 0.85

        for i, r in enumerate(verse_records, 1):
            records.append({
                "alignment_id": f"align.{verse_id}.wlc-kjv1769.{i:02d}",
                "alignment_group_id": r.get("alignment_group_id"),
                "verse_id": verse_id,
                "source_text_id": "wlc",
                "target_text_id": "kjv1769",
                "source_morpheme_id": r["source_morpheme_id"],
                "target_morpheme_id": r["target_morpheme_id"],
                "source_token_id": None,
                "target_token_id": None,
                "confidence": r["confidence"],
                "alignment_type": r["alignment_type"],
            })

    return records


def build_greek_alignments(grc_morphemes: list, grc_lemmas: dict, eng_words: list,
                           eng_morphemes: list, raw_chunks: dict) -> list:
    """Build Greek->English morpheme alignments for John 1.

    Greek morphemes are one-per-word, so the Hebrew prefix-morpheme machinery
    does not apply. Each Greek morpheme is aligned to an English word via
    Strong's number bridging: the KJV Raw chunk attribution assigns G-codes to
    English words, then a supplementary gloss pass lets unassigned G-codes
    claim stopword targets (e.g. the Greek article -> "the"). Greek words with
    no English correspondence (TR/SBLGNT divergences, untranslated articles)
    receive a NONE alignment to their closest structural English morpheme.
    """
    verse_ids = sorted(
        {m["verse_id"] for m in grc_morphemes if m["verse_id"].startswith("JHN.")},
        key=lambda x: tuple(map(int, x.split(".")[1:])),
    )
    eng_by_verse = {}
    for w in eng_words:
        if w["verse_id"].startswith("JHN."):
            eng_by_verse.setdefault(w["verse_id"], []).append(w)
    eng_morph_by_verse = {}
    for em in eng_morphemes:
        if em["verse_id"].startswith("JHN."):
            eng_morph_by_verse.setdefault(em["verse_id"], []).append(em)
    grc_by_verse = {}
    for m in grc_morphemes:
        if m["verse_id"].startswith("JHN."):
            grc_by_verse.setdefault(m["verse_id"], []).append(m)

    records = []
    for verse_id in verse_ids:
        grc_morphs = sorted(grc_by_verse[verse_id], key=lambda m: m["position"])
        eng_ws = sorted(eng_by_verse.get(verse_id, []), key=lambda w: w["position"])
        eng_ms = sorted(eng_morph_by_verse.get(verse_id, []), key=lambda m: m["position"])
        chunks = raw_chunks.get(verse_id, [])

        attr = {}
        assigned = set()
        for chunk in chunks:
            chunk_attr, clean = attribute_chunk(chunk)
            for word, strongs in chunk_attr.items():
                attr.setdefault(word, []).extend(strongs)
                assigned.update(strongs)
            for s in chunk.get("strongs", []):
                if s in assigned:
                    continue
                for w in clean:
                    if w in attr:
                        continue
                    if gloss_match([w], s):
                        attr.setdefault(w, []).append(s)
                        assigned.add(s)
                        break

        used = set()
        verse_records = []
        for gm in grc_morphs:
            lemma = grc_lemmas.get(gm["lemma_id"], {})
            sid = lemma.get("strongs_id")
            if sid:
                cands = [
                    w for w in eng_ws
                    if sid in attr.get(w["surface"], []) and w["word_id"] not in used
                ]
                uniq = {}
                for w in cands:
                    uniq.setdefault(w["surface"], w)
                best = None
                for c in uniq.values():
                    if gloss_match([c["surface"]], sid):
                        best = c
                        break
                if best is None and uniq:
                    best = next(iter(uniq.values()))
                if best:
                    verse_records.append({
                        "source_morpheme_id": gm["morpheme_id"],
                        "target_morpheme_id": _eng_morph_id(best, eng_ms),
                        "word_id": gm["word_id"],
                        "alignment_type": "translation",
                        "confidence": 0.9,
                    })
                    used.add(best["word_id"])
                    continue
            verse_records.append({
                "source_morpheme_id": gm["morpheme_id"],
                "target_morpheme_id": _closest_eng_morph(gm, grc_morphs, eng_ms),
                "word_id": gm["word_id"],
                "alignment_type": "none",
                "confidence": 0.7,
            })

        for i, r in enumerate(verse_records, 1):
            records.append({
                "alignment_id": f"align.{verse_id}.sblgnt-kjv1769.{i:02d}",
                "alignment_group_id": None,
                "verse_id": verse_id,
                "source_text_id": "sblgnt",
                "target_text_id": "kjv1769",
                "source_morpheme_id": r["source_morpheme_id"],
                "target_morpheme_id": r["target_morpheme_id"],
                "source_token_id": None,
                "target_token_id": None,
                "confidence": r["confidence"],
                "alignment_type": r["alignment_type"],
            })

    return records


def _is_root_morpheme(m: dict, verse_morphs: list) -> bool:
    word_morphs = [x for x in verse_morphs if x["word_id"] == m["word_id"]]
    if not word_morphs:
        return False
    return m["morpheme_id"] == max(word_morphs, key=lambda x: x["position_in_word"] or 0)["morpheme_id"]


def _eng_morph_id(eng_target, eng_ms: list):
    if isinstance(eng_target, dict):
        target_wid = eng_target["word_id"]
        for em in eng_ms:
            if em["word_id"] == target_wid:
                return em["morpheme_id"]
        return None
    for em in eng_ms:
        if em["surface"] == eng_target:
            return em["morpheme_id"]
    return None


def _closest_eng_morph(hm: dict, heb_morphs: list, eng_ms: list) -> str:
    if not eng_ms:
        return None
    idx = [x["morpheme_id"] for x in heb_morphs].index(hm["morpheme_id"])
    total_h = len(heb_morphs)
    total_e = len(eng_ms)
    e_idx = min(total_e - 1, round(idx * total_e / total_h)) if total_h else 0
    return eng_ms[e_idx]["morpheme_id"]


def build_core():
    languages = [
        {"language_id": "heb", "name": "Biblical Hebrew", "iso639_3": "heb", "text_direction": "rtl"},
        {"language_id": "grc", "name": "Koine Greek", "iso639_3": "grc", "text_direction": "ltr"},
        {"language_id": "eng", "name": "English", "iso639_3": "eng", "text_direction": "ltr"},
    ]

    books = [
        {
            "book_id": "GEN",
            "name": "Genesis",
            "abbreviation": "Gen",
            "canonical_name": None,
            "canon_order": 1,
            "testament": "OT",
        },
        {
            "book_id": "JHN",
            "name": "John",
            "abbreviation": "John",
            "canonical_name": None,
            "canon_order": 2,
            "testament": "NT",
        },
    ]

    chapters = [
        {"chapter_id": "GEN.1", "book_id": "GEN", "chapter": 1, "title": None},
        {"chapter_id": "JHN.1", "book_id": "JHN", "chapter": 1, "title": None},
    ]

    verses = []
    for v in range(1, 32):
        verses.append(
            {
                "verse_id": f"GEN.1.{v}",
                "book_id": "GEN",
                "chapter_id": "GEN.1",
                "chapter": 1,
                "verse": v,
            }
        )
    for v in range(1, 52):
        verses.append(
            {
                "verse_id": f"JHN.1.{v}",
                "book_id": "JHN",
                "chapter_id": "JHN.1",
                "chapter": 1,
                "verse": v,
            }
        )

    traditions = [
        {
            "tradition_id": "masoretic",
            "name": "Masoretic Text",
            "language_id": "heb",
            "description": "Traditional Hebrew Bible textual tradition",
        },
        {
            "tradition_id": "sblgnt",
            "name": "SBL Greek New Testament",
            "language_id": "grc",
            "description": "Critical Greek New Testament tradition (SBLGNT edition)",
        },
        {
            "tradition_id": "king_james",
            "name": "King James tradition",
            "language_id": "eng",
            "description": "King James English translation tradition",
        },
    ]

    sources = [
        {
            "text_id": "wlc",
            "name": "Open Scriptures Hebrew Bible",
            "abbreviation": "OSHB",
            "language_id": "heb",
            "tradition_id": "masoretic",
            "editor_or_compiler": "Open Scriptures",
            "year": 2021,
            "license": "CC BY 4.0",
            "books_included": ["GEN"],
        },
        {
            "text_id": "sblgnt",
            "name": "SBL Greek New Testament",
            "abbreviation": "SBLGNT",
            "language_id": "grc",
            "tradition_id": "sblgnt",
            "editor_or_compiler": "Michael W. Holmes",
            "year": 2010,
            "license": "CC BY 4.0",
            "books_included": ["JHN"],
        },
        {
            "text_id": "kjv1769",
            "name": "King James Version (1769)",
            "abbreviation": "KJV",
            "language_id": "eng",
            "tradition_id": "king_james",
            "editor_or_compiler": None,
            "year": 1769,
            "license": "Public Domain / CrossWire public license",
            "books_included": ["GEN", "JHN"],
        },
    ]

    return languages, books, chapters, verses, traditions, sources


def main():
    if not SWORD_PATH.exists():
        raise RuntimeError("SWORD workspace missing; run scripts/prepare_sword_modules.sh")

    if EXAMPLES_ROOT.exists():
        shutil.rmtree(EXAMPLES_ROOT)

    languages, books, chapters, verses, traditions, sources = build_core()

    heb_words, heb_morphemes, heb_tokens, heb_lemmas, strongs_entries = parse_oshb_genesis()
    grc_words, grc_morphemes, grc_tokens, grc_lemmas, grc_strongs_entries = parse_morphgnt_john()
    strongs_entries.extend(grc_strongs_entries)
    eng_words_gen, eng_tokens_gen, eng_verse_texts_gen = parse_kjv("GEN", 1)
    eng_words_jhn, eng_tokens_jhn, eng_verse_texts_jhn = parse_kjv("JHN", 1)
    eng_words = eng_words_gen + eng_words_jhn
    eng_tokens = eng_tokens_gen + eng_tokens_jhn
    eng_verse_texts = {**eng_verse_texts_gen, **eng_verse_texts_jhn}

    heb_lemma_map = {l["lemma_id"]: l for l in heb_lemmas}
    grc_lemma_map = {l["lemma_id"]: l for l in grc_lemmas}

    gen_chunks = parse_kjv_raw("GEN", 1)
    jhn_chunks = parse_kjv_raw("JHN", 1)
    eng_attribution = {}
    for verse_chunks in gen_chunks.values():
        for chunk in verse_chunks:
            chunk_attr, _ = attribute_chunk(chunk)
            for word, strongs in chunk_attr.items():
                eng_attribution.setdefault(word, []).extend(strongs)

    eng_lemmas, eng_lemma_by_base = build_english_lemmas(eng_words, eng_attribution)
    eng_morphemes = build_english_morphemes(eng_words, eng_lemma_by_base)

    alignments = build_alignments(
        heb_morphemes, eng_words, eng_morphemes, heb_lemma_map, gen_chunks
    )
    grc_alignments = build_greek_alignments(
        grc_morphemes, grc_lemma_map, eng_words, eng_morphemes, jhn_chunks
    )

    # core
    write_json(EXAMPLES_ROOT / "core" / "languages.json", languages)
    write_json(EXAMPLES_ROOT / "core" / "books.json", books)
    write_json(EXAMPLES_ROOT / "core" / "chapters.json", chapters)
    write_json(EXAMPLES_ROOT / "core" / "verses.json", verses)
    write_json(EXAMPLES_ROOT / "core" / "traditions.json", traditions)
    write_json(EXAMPLES_ROOT / "core" / "sources.json", sources)
    write_json(EXAMPLES_ROOT / "core" / "strongs.json", strongs_entries)

    # lemmas
    write_json(EXAMPLES_ROOT / "lemmas" / "lemmas_heb.json", heb_lemmas)
    write_json(EXAMPLES_ROOT / "lemmas" / "lemmas_grc.json", grc_lemmas)
    write_json(EXAMPLES_ROOT / "lemmas" / "lemmas_eng.json", eng_lemmas)

    # texts
    write_json(EXAMPLES_ROOT / "texts" / "heb" / "wlc" / "words.json", heb_words)
    write_json(EXAMPLES_ROOT / "texts" / "heb" / "wlc" / "morphemes.json", heb_morphemes)
    write_json(EXAMPLES_ROOT / "texts" / "heb" / "wlc" / "tokens.json", heb_tokens)
    write_json(EXAMPLES_ROOT / "texts" / "grc" / "sblgnt" / "words.json", grc_words)
    write_json(EXAMPLES_ROOT / "texts" / "grc" / "sblgnt" / "morphemes.json", grc_morphemes)
    write_json(EXAMPLES_ROOT / "texts" / "grc" / "sblgnt" / "tokens.json", grc_tokens)
    write_json(EXAMPLES_ROOT / "texts" / "eng" / "kjv1769" / "words.json", eng_words)
    write_json(EXAMPLES_ROOT / "texts" / "eng" / "kjv1769" / "morphemes.json", eng_morphemes)
    write_json(EXAMPLES_ROOT / "texts" / "eng" / "kjv1769" / "tokens.json", eng_tokens)

    # verse_text (optional helper)
    heb_verse_text = build_verse_text(heb_words, "wlc")
    grc_verse_text = build_verse_text(grc_words, "sblgnt")
    eng_verse_text = [
        {"verse_id": vid, "text_id": "kjv1769", "text": txt}
        for vid, txt in sorted(eng_verse_texts.items(), key=lambda x: tuple(map(int, x[0].split(".")[1:])))
    ]
    write_json(EXAMPLES_ROOT / "texts" / "heb" / "wlc" / "verse_text.json", heb_verse_text)
    write_json(EXAMPLES_ROOT / "texts" / "grc" / "sblgnt" / "verse_text.json", grc_verse_text)
    write_json(EXAMPLES_ROOT / "texts" / "eng" / "kjv1769" / "verse_text.json", eng_verse_text)

    # alignments
    write_json(EXAMPLES_ROOT / "alignments" / "wlc-kjv1769.json", alignments)
    write_json(EXAMPLES_ROOT / "alignments" / "sblgnt-kjv1769.json", grc_alignments)

    digest = hashlib.sha256()
    for path in sorted(EXAMPLES_ROOT.rglob("*.json")):
        digest.update(path.relative_to(EXAMPLES_ROOT).as_posix().encode("utf-8"))
        digest.update(path.read_bytes())
    dataset_descriptor = {
        "dataset_id": str(
            uuid.uuid5(uuid.NAMESPACE_URL, f"openbiblicaldataset:examples:{digest.hexdigest()}")
        ),
        "dataset_name": "OpenBiblicalDataset Examples (Gen 1, John 1)",
        "dataset_version": "0.1.0-example",
        "build_timestamp": "2026-03-14T00:00:00Z",
        "dataset_license": "CC BY-SA 4.0",
        "schema_version": "0.2.0",
    }
    write_json(EXAMPLES_ROOT / "core" / "dataset.json", dataset_descriptor)

    print(f"Wrote example dataset to {EXAMPLES_ROOT}")


if __name__ == "__main__":
    main()
