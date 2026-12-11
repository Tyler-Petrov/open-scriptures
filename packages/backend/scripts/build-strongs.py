#!/usr/bin/env python3
"""Build KJV word links from pinned CrossWire OSIS word boundaries.

The shared dictionary is a separate dataset and is not rebuilt by this command.
No neighboring-tag propagation or cross-verse borrowing is performed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import urllib.request

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND.parents[1] / "apps/mobile/scripts"))
from kjv_source import book_order, load_book

REVISION = "d490be7e34762deb2c76cb2c1306d4808e27890d"
SOURCE_URL = f"https://gitlab.com/crosswire-bible-society/kjv/-/raw/{REVISION}/kjv.osis.xml"
SOURCE_SHA256 = "4bcbfe45722fca396adbeac9c81025bbb173cb1e30296da90864f0400cb0e3f5"
OSIS_BOOKS = "Gen Exod Lev Num Deut Josh Judg Ruth 1Sam 2Sam 1Kgs 2Kgs 1Chr 2Chr Ezra Neh Esth Job Ps Prov Eccl Song Isa Jer Lam Ezek Dan Hos Joel Amos Obad Jonah Mic Nah Hab Zeph Hag Zech Mal Matt Mark Luke John Acts Rom 1Cor 2Cor Gal Eph Phil Col 1Thess 2Thess 1Tim 2Tim Titus Phlm Heb Jas 1Pet 2Pet 1John 2John 3John Jude Rev".split()


def verified_source(path=None):
    path = Path(path) if path else Path.home() / ".cache/open-scripture-crosswire" / f"{REVISION}.xml"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(SOURCE_URL, timeout=60) as response:
            content = response.read()
        if hashlib.sha256(content).hexdigest() != SOURCE_SHA256:
            raise ValueError("CrossWire download checksum mismatch")
        path.write_bytes(content)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("CrossWire source checksum mismatch")
    return path

import xml.etree.ElementTree as ET
import re
import unicodedata

TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
STRONG = re.compile(r"strong:([GH])0*([1-9][0-9]*)([a-zA-Z]?)\Z")


def parse_osis(path):
    """Read the source's explicit word boundaries and paired verse milestones."""
    verses = {}
    current = None
    group = 0

    def walk(element, codes=(), supplied=False, word_id=None):
        nonlocal current, group
        tag = element.tag.rsplit("}", 1)[-1]
        if tag in {"header", "note", "title"}:
            return
        if tag == "verse":
            if "sID" in element.attrib:
                if current is not None:
                    raise ValueError("Overlapping verse milestones")
                current = element.attrib["sID"]
                if current in verses:
                    raise ValueError("Duplicate verse milestone")
                verses[current] = []
            elif "eID" in element.attrib:
                if current != element.attrib["eID"]:
                    raise ValueError("Mismatched verse milestone")
                current = None
            return
        if tag == "w":
            found = []
            for value in element.get("lemma", "").split():
                if value.startswith("strong:"):
                    match = STRONG.fullmatch(value)
                    if not match:
                        raise ValueError(f"Invalid Strong's attribute: {value}")
                    found.append("".join(match.groups()))
            codes = tuple(dict.fromkeys(found))
            group += 1
            word_id = group
        if tag == "transChange" and element.get("type") == "added":
            supplied = True
            group += 1
            word_id = group

        def append(text):
            if current is not None and text:
                verses[current].append((text, () if supplied else codes, supplied, word_id))

        append(element.text)
        for child in element:
            walk(child, codes, supplied, word_id)
            append(child.tail)

    walk(ET.parse(path).getroot())
    if current is not None:
        raise ValueError("Unclosed verse milestone")
    return verses


def project_spans(text, segments):
    """Apply explicit groups only when both editions have the same word sequence.

    Output always uses the server's text. Punctuation and case differences are
    tolerated, but no word can be inserted, deleted, substituted, or reordered.
    Internal group IDs are XML element identities, not original-language word IDs.
    """
    source = "".join(segment[0] for segment in segments)
    source_tokens = list(TOKEN.finditer(source))
    target_tokens = list(TOKEN.finditer(text))
    def fold(value):
        return unicodedata.normalize("NFC", value).casefold()
    if [fold(m[0]) for m in source_tokens] != [fold(m[0]) for m in target_tokens]:
        return None
    labels = [metadata for value, *metadata in segments for _ in value]
    output = [((), False, None)] * len(text)
    previous = None
    for source_token, target_token in zip(source_tokens, target_tokens):
        metadata = labels[source_token.start():source_token.end()]
        # Do not guess a mapping if markup splits a word internally.
        if not metadata or any(value != metadata[0] for value in metadata):
            return None
        codes, supplied, group = metadata[0]
        label = (codes, supplied, group)
        output[target_token.start():target_token.end()] = [label] * len(target_token[0])
        # Spaces/punctuation inside the same explicit group belong to that group.
        if previous is not None and group is not None and previous[1] == label:
            output[previous[0]:target_token.start()] = [label] * (target_token.start() - previous[0])
        previous = (target_token.end(), label)
    spans = []
    start = 0
    for end in range(1, len(text) + 1):
        if end == len(text) or output[end] != output[start]:
            codes, supplied, _ = output[start]
            spans.append([text[start:end], list(codes) if codes else 0] + ([1] if supplied else []))
            start = end
    return spans


def main(path=None):
    source = parse_osis(verified_source(path))
    if len(source) != 31102:
        raise ValueError("Expected all 31,102 canonical KJV verses")
    dictionary = json.loads((BACKEND / "data/strongs/dict.json").read_text())
    output = {}; occurrences = {}; rejected = []; matched = ordinal = 0
    source_codes = {code for segments in source.values() for _, codes, _, _ in segments for code in codes}
    if source_codes - dictionary.keys():
        raise ValueError(f"Dictionary missing source codes: {source_codes - dictionary.keys()}")
    for (abbrev, name), osis in zip(book_order(), OSIS_BOOKS, strict=True):
        chapters = []
        for ci, chapter in enumerate(load_book(name)["chapters"], 1):
            verses = []
            for vi, text in enumerate(chapter, 1):
                ordinal += 1
                key = f"{osis}.{ci}.{vi}"
                spans = project_spans(text, source[key])
                if spans is None:
                    verses.append(0)
                    rejected.append(f"{abbrev}.{ci}.{vi}")
                    continue
                if "".join(span[0] for span in spans) != text:
                    raise ValueError(f"Changed Scripture text: {key}")
                matched += 1
                verses.append(spans)
                for code in dict.fromkeys(code for span in spans if span[1] for code in span[1]):
                    occurrences.setdefault(code, []).append(ordinal - 1)
            chapters.append(verses)
        output[f"{name}.json"] = {"book": abbrev, "chapters": chapters}
    if ordinal != 31102 or matched < 30000:
        raise ValueError(f"Unexpected source coverage: {matched}/{ordinal}")
    out = BACKEND / "data/strongs/KJV"
    for name, data in {**output, "occurrences.json": occurrences}.items():
        (out / name).write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")))
    metadata = {
        "source": "CrossWire KJV 3.1", "revision": REVISION, "url": SOURCE_URL,
        "sha256": SOURCE_SHA256,
        "attribution": "CrossWire Bible Society, copyright 2003-2023. General public license to use this text for any purpose; see upstream kjv.conf About and DistributionLicense.",
        "licenseUrl": f"https://gitlab.com/crosswire-bible-society/kjv/-/blob/{REVISION}/kjv.conf",
        "translationText": "aruljohn/Bible-kjv, current server wording preserved",
        "alignmentMethod": "Explicit OSIS w boundaries; identical case-folded word sequences required; supplied words excluded; no phrase expansion",
        "canonicalVerses": ordinal, "matchedVerses": matched,
        "rejectedVerses": rejected,
        "limitations": [
            "CrossWire annotations are not BLB's reviewed alignments.",
            "CrossWire groups H853 with created in Genesis 1:1; BLB shows that occurrence separately with no English word.",
            "CrossWire documents inherited backward-greedy OT groupings and planned corrections. This importer preserves explicit boundaries and adds none.",
            "This output contains lexicon links, not a complete Hebrew/Greek interlinear or original-word occurrence inventory.",
        ],
    }
    (BACKEND / "data/strongs/kjv-source.json").write_text(json.dumps(metadata, ensure_ascii=False, indent=2)+"\n")
    print(f"CrossWire {REVISION}: {matched}/{ordinal} verses matched; {len(rejected)} rejected; {len(occurrences)} occurrence codes")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--osis", help="Local copy of the pinned XML; checksum is always verified")
    args.add_argument("--alignments-only", action="store_true", help="Compatibility flag; this builder always preserves the separate dictionary")
    main(args.parse_args().osis)
