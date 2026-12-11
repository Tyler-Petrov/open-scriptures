#!/usr/bin/env python3
"""Download and inspect Bible Tags. Research only: never imports into Convex.

Python standard library only. Run with --output PATH to retain the audit.
Tags retain original word/part IDs and upstream status. Counts are records, not
complete verses. Multiple text revisions can exist at one verse reference.
"""

import argparse
import base64
import collections
import hashlib
import json
from pathlib import Path
import re
import urllib.request


USFM_REVISION = "c2e6f07a04e3595313421ca4210ab317a9c89266"
USFM_URL = (
    "https://raw.githubusercontent.com/educational-resources-and-services/"
    f"bibletags-usfm/{USFM_REVISION}/usfm/uhb/01-GEN.usfm"
)
VERSIONS = ("kjv", "esv", "nasb", "niv11")

# KJV text, including the unlinked translator-supplied second "was" in 1:2.
# BLB reverse interlinear rows inspected in the browser September 5, 2026.
# Nulls preserve differences in how BLB and Bible Tags group function words.
SAMPLES = {
    "01001001": {
        "text": "In the beginning God created the heaven and the earth.",
        "expected": "H7225 H7225 H7225 H430 H1254 H8064 H8064 H853 H776 H776",
        "url": "https://www.blueletterbible.org/kjv/gen/1/1/t_conc_1001",
        "supplied": [],
    },
    "01001002": {
        "text": "And the earth was without form, and void; and darkness was upon the face of the deep. And the Spirit of God moved upon the face of the waters.",
        "expected": "H776 H776 H776 H1961 H8414 H8414 H922 H922 H2822 H2822 - H5921 H6440 H6440 H8415 H8415 H8415 H7307 H7307 H7307 H430 H430 H7363 H5921 H6440 H6440 H4325 H4325 H4325",
        "url": "https://www.blueletterbible.org/kjv/gen/1/2/t_conc_1002",
        "supplied": [11],
    },
    "01001003": {
        "text": "And God said, Let there be light: and there was light.",
        "expected": "H559 H430 H559 H1961 H1961 H1961 H216 H1961 H1961 H1961 H216",
        "url": "https://www.blueletterbible.org/kjv/gen/1/3/t_conc_1003",
        "supplied": [],
    },
}


def fetch(url, cache, name):
    path = cache / name
    if not path.exists():
        with urllib.request.urlopen(url, timeout=60) as response:
            raw = response.read()
        # Avoid accepting a partial response as a cache entry on interruption.
        temporary = path.with_suffix(".tmp")
        temporary.write_bytes(raw)
        temporary.replace(path)
    raw = path.read_bytes()
    return raw, {"url": url, "sha256": hashlib.sha256(raw).hexdigest()}


def words(text):
    # The English pilot has no contractions or hyphens. Production must use
    # Bible Tags' actual per-version tokenizer; do not generalize this regex.
    return re.findall(r"[A-Za-z]+", text)


def words_hash(tokens):
    raw = json.dumps([t.lower() for t in tokens], separators=(",", ":")).encode()
    # Upstream uses truncated MD5 as a compatibility key, not a security hash.
    return base64.b64encode(hashlib.md5(raw).digest()).decode()[:4]


def original_words(usfm):
    result = {}
    for surface, raw_attrs in re.findall(r"\\w ([^|]+)\|(.+?)\\w\*", usfm):
        attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', raw_attrs))
        identifier = attrs.get("x-id")
        if not identifier:
            continue
        strong = attrs.get("strong", "")
        # Bible Tags has a trailing disambiguation digit: H72250 => H7225.
        parent = [f"{prefix}{int(number)}" for prefix, number in re.findall(r"([HG])(\d{4})\d", strong)]
        result[identifier] = {
            "surface": surface,
            "strongParts": strong.split(":"),
            "parentStrongs": parent,
        }
    return result


def decode(tags, originals, token_count, supplied=()):
    links = []
    for tag in tags:
        positions = sorted(set(tag["t"]))
        if any(not isinstance(i, int) or not 1 <= i <= token_count for i in positions):
            raise ValueError("Target index outside this verse")
        sources = []
        for identifier in tag["o"]:
            word_id, _, part = identifier.partition("|")
            word = originals[word_id]
            part_index = int(part or "1") - 1
            if not 0 <= part_index < len(word["strongParts"]):
                raise ValueError(f"Invalid word part: {identifier}")
            sources.append({
                "id": identifier,
                "partTag": word["strongParts"][part_index],
                "parentStrongs": word["parentStrongs"],
            })
        # Keep explicit empty-source and empty-target groups. They distinguish
        # supplied English / untranslated originals from missing annotations.
        links.append({
            "targetPositions": [i for i in positions if i not in supplied],
            "excludedSuppliedPositions": [i for i in positions if i in supplied],
            "sources": sources,
        })
    return links


def audit_samples(records, originals):
    findings = []
    for loc, sample in SAMPLES.items():
        tokens = words(sample["text"])
        compatible = [r for r in records if r["loc"] == loc and r["wordsHash"] == words_hash(tokens)]
        if len(compatible) != 1:
            raise ValueError(f"{loc}: expected one text-compatible record, found {len(compatible)}")
        row = compatible[0]
        links = decode(json.loads(row["tags"]), originals, len(tokens), sample["supplied"])
        actual = collections.defaultdict(set)
        for link in links:
            for position in link["targetPositions"]:
                for source in link["sources"]:
                    actual[position].update(source["parentStrongs"])
        expected = sample["expected"].split()
        if len(expected) != len(tokens):
            raise ValueError("Invalid benchmark length")
        differences = []
        linked_agreements = 0
        for position, (token, code) in enumerate(zip(tokens, expected), 1):
            wanted = set() if code == "-" else {code}
            if wanted != actual[position]:
                differences.append({"position": position, "word": token,
                                    "blb": sorted(wanted), "candidate": sorted(actual[position])})
            elif wanted:
                linked_agreements += 1
        findings.append({
            "loc": loc, "reference": sample["url"], "status": row["status"],
            "textHashMatched": True, "linkedWordAgreements": linked_agreements,
            "differences": differences, "links": links,
        })
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, default=Path.home() / ".cache/open-scripture-bibletags-audit")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.cache.mkdir(parents=True, exist_ok=True)
    inventory = {}
    datasets = {}
    for version in VERSIONS:
        raw, provenance = fetch(f"https://downloads.bibletags.org/downloads/tagsets-{version}.json", args.cache, f"{version}.json")
        records = json.loads(raw)
        datasets[version] = records
        inventory[version] = {
            **provenance, "records": len(records),
            "distinctReferences": len({r["loc"] for r in records}),
            "statuses": dict(collections.Counter(r["status"] for r in records)),
            "recordsWithNonemptyLinks": sum(any(t["o"] and t["t"] for t in json.loads(r["tags"])) for r in records),
        }
    raw, provenance = fetch(USFM_URL, args.cache, "genesis.usfm")
    samples = audit_samples(datasets["kjv"], original_words(raw.decode()))
    result = {
        "purpose": "Research audit; not a production import or complete-coverage claim",
        "inventory": inventory, "originalSource": provenance,
        "comparison": "Original word parts collapsed to parent Strong's codes only for BLB comparison; stored links preserve parts",
        "samples": samples,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"inventory": inventory, "samples": [{k: v for k, v in s.items() if k != "links"} for s in samples]}, indent=2))


if __name__ == "__main__":
    main()
