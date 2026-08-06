#!/usr/bin/env python3
import hashlib
import json
import os
import re
import shutil
import subprocess
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
EXAMPLES_ROOT = REPO_ROOT / "examples" / "gen1_jhn1"
SWORD_PATH = REPO_ROOT / "tools" / "sword_modules"


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")


def diatheke(module: str, key: str) -> str:
    env = os.environ.copy()
    env["SWORD_PATH"] = str(SWORD_PATH)
    cmd = ["diatheke", "-b", module, "-k", key]
    return subprocess.check_output(cmd, env=env, text=True)


def diatheke_plain(module: str, key: str) -> str:
    env = os.environ.copy()
    env["SWORD_PATH"] = str(SWORD_PATH)
    cmd = ["diatheke", "-b", module, "-f", "plain", "-k", key]
    return subprocess.check_output(cmd, env=env, text=True)


def normalize_transliteration(value: str) -> str:
    value = value.lower()
    value = re.sub(r"[^a-z0-9._-]", "", value)
    return value or "x"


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
    """Normalize a raw gloss token by removing parenthetical variants.
    
    Examples:
        chief(-est) -> chief
        first(-fruits, part, time) -> first
        principal thing -> principal thing
    """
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
    """Expand Strong's parenthetical forms algorithmically.
    
    Pattern: BASE(-A, B, C) expands to: BASE, BASE-A, BASE-B, BASE-C
    No semantic interpretation required.
    """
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
        "א": "a",
        "ב": "b",
        "ג": "g",
        "ד": "d",
        "ה": "h",
        "ו": "v",
        "ז": "z",
        "ח": "ch",
        "ט": "t",
        "י": "y",
        "כ": "k",
        "ך": "k",
        "ל": "l",
        "מ": "m",
        "ם": "m",
        "נ": "n",
        "ן": "n",
        "ס": "s",
        "ע": "a",
        "פ": "p",
        "ף": "p",
        "צ": "ts",
        "ץ": "ts",
        "ק": "q",
        "ר": "r",
        "ש": "sh",
        "ת": "t",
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
        for w in verse.findall(".//osis:w", ns):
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
                tail = "/".join(lemma_parts[len(surface_parts) - 1 :])
                lemma_parts = head + [tail]

            for idx, segment in enumerate(surface_parts):
                lemma_component = lemma_parts[idx].strip()
                strongs_id = None
                translit = None

                digits = "".join(re.findall(r"\d+", lemma_component))
                if digits:
                    strongs_id = f"H{int(digits)}"
                    translit, raw_glosses, gloss_normalized, expanded_glosses = parse_strongs_hebrew(int(digits))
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

                morphemes.append(
                    {
                        "morpheme_id": f"{verse_id}.wlc.m{morph_pos}",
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
                morph_pos += 1

            word_pos += 1

    return words, morphemes, list(lemmas.values()), list(strongs_entries.values())


def parse_sblgnt_john():
    path = REPO_ROOT / "source_texts" / "sblgnt" / "xml" / "John.xml"
    root = ET.parse(path).getroot()
    verse_re = re.compile(r"John (\d+):(\d+)$")

    words = []
    current_verse = None
    word_pos = 0

    for pnode in root.findall(".//p"):
        for el in list(pnode):
            if el.tag == "verse-number":
                m = verse_re.match(el.attrib.get("id", ""))
                if not m or int(m.group(1)) != 1:
                    current_verse = None
                    word_pos = 0
                    continue
                current_verse = f"JHN.1.{int(m.group(2))}"
                word_pos = 0
                continue
            if el.tag == "w" and current_verse:
                surface = (el.text or "").strip()
                if not surface:
                    continue
                word_pos += 1
                words.append(
                {
                    "word_id": f"{current_verse}.sblgnt.w{word_pos}",
                    "verse_id": current_verse,
                    "text_id": "sblgnt",
                    "position": word_pos,
                    "surface": surface,
                    "normalized": None,
                }
            )

    return words


def parse_kjv(book: str, chapter: int):
    book_map = {"GEN": "Genesis", "JHN": "John"}
    key = f"{book_map[book]} {chapter}"
    text = diatheke_plain("KJV", key)
    words = []
    verse_texts = {}
    current_ref = None
    current_text = ""
    header_re = re.compile(r"^" + book_map[book] + r"\s+\d+:\d+:")

    def flush():
        nonlocal current_ref, current_text, words
        if not current_ref:
            return
        chap_str, verse_str = current_ref.split(":")
        verse_id = f"{book}.{int(chap_str)}.{int(verse_str)}"
        verse_texts[verse_id] = current_text.strip()
        tokens = re.findall(r"[A-Za-z]+(?:'[A-Za-z]+)?", current_text)
        for idx, token in enumerate(tokens, 1):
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
        current_ref = None
        current_text = ""

    for line in text.splitlines():
        line = line.strip()
        if not line or line == "(KJV)":
            continue
        if header_re.match(line):
            flush()
            head_match = re.match(
                r"^" + book_map[book] + r"\s+(\d+):(\d+):\s?(.*)$", line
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
    return words, verse_texts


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

    heb_words, heb_morphemes, heb_lemmas, strongs_entries = parse_oshb_genesis()
    grc_words = parse_sblgnt_john()
    eng_words_gen, eng_verse_texts_gen = parse_kjv("GEN", 1)
    eng_words_jhn, eng_verse_texts_jhn = parse_kjv("JHN", 1)
    eng_words = eng_words_gen + eng_words_jhn
    eng_verse_texts = {**eng_verse_texts_gen, **eng_verse_texts_jhn}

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

    # texts
    write_json(EXAMPLES_ROOT / "texts" / "heb" / "wlc" / "words.json", heb_words)
    write_json(EXAMPLES_ROOT / "texts" / "heb" / "wlc" / "morphemes.json", heb_morphemes)
    write_json(EXAMPLES_ROOT / "texts" / "grc" / "sblgnt" / "words.json", grc_words)
    write_json(EXAMPLES_ROOT / "texts" / "eng" / "kjv1769" / "words.json", eng_words)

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

    # alignments intentionally omitted (no English or Greek morphemes)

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
        "dataset_license": "MIT",
        "schema_version": "0.2.0",
    }
    write_json(EXAMPLES_ROOT / "core" / "dataset.json", dataset_descriptor)

    print(f"Wrote example dataset to {EXAMPLES_ROOT}")


if __name__ == "__main__":
    main()
