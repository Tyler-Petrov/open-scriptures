# Strong's word links and data sources

Checked September 4, 2026 while extending PR #3.

A translation text, an original-language text, a lexicon, and the links between particular words
are distinct datasets. A Strong's number identifies a dictionary entry. A source-word ID identifies
an occurrence in a particular source verse; several occurrences can share one dictionary entry.

## What Blue Letter Bible documents

BLB's [March 2024 announcement](https://blogs.blueletterbible.org/blb/2024/03/08/remapped-hebrew-data/)
says its team remapped Hebrew to English for KJV and NASB95 between March 2021 and November 2023.
It describes over 46,000 verses, over 532,000 Hebrew words across both versions, and over 2,000
hours of work. It explicitly describes one-to-many and many-to-one relationships. This was
remapping its study data, not making new Bible translations. The announcement explains the
accuracy goal; it does not establish why every earlier mapping needed revision.

BLB's [FAQ and data credits](https://www.blueletterbible.bible/contact/contact_gen.cfm) describe
licensed use of Larry Pierce's Online Bible lexicon work, including Strong's, Thayer's, and
Brown–Driver–Briggs/Gesenius material. BLB asks people seeking reuse to describe the exact material
and intended use. We have not obtained a BLB data agreement, private API access, or export, and
have not found a documented public word-alignment API. Publicly viewable pages do not establish
that BLB offers a reusable dataset. This PR does not import BLB content or claim matching accuracy.

## Standards and open sources

[USFM's character-attribute specification](https://docs.usfm.bible/usfm/3.1.1/char/attributes.html)
defines `lemma`, `strong`, and `srcloc` attributes and supports multiple Strong's values. It also
allows older word markup without those attributes. Thus the standard can represent annotations,
but the existence of a translation file does not mean those annotations have been supplied.

[STEPBible-Data](https://github.com/STEPBible/STEPBible-Data) publishes data under CC BY 4.0,
including tagged Hebrew/Greek texts, lexicons, and Translators Tags for ESV. Its repository asks
for attribution and records of modifications. This is a candidate for a separate importer and
coverage review, not data included in this PR. Rights and editions of translation text need to
be checked separately from permission to use tagging data.

## September 5 source audit and replacement

The prior `kaiserlik/kjv` source was inspected at its sole Genesis file commit,
`ab09076f8767`, including the next verses. The raw Genesis 1:1 lacks H776 at its end;
1:2 has its own H776 on its opening earth phrase, but lacks H4325 on its ending waters phrase.
Across Genesis 1:1–3 together, the scraped source has one fewer H776, H4325, and H216 than
CrossWire's explicit markup. These omissions are not tags carried into the next verse.
Fixtures and a regression test preserve this evidence. The scraper's README does not document
phrase boundaries or a cross-verse convention. Its data is no longer used to build word links.

The replacement is [CrossWire KJV 3.1](https://gitlab.com/crosswire-bible-society/kjv), pinned to
`d490be7e34762deb2c76cb2c1306d4808e27890d`. The source XML SHA-256 is
`4bcbfe45722fca396adbeac9c81025bbb173cb1e30296da90864f0400cb0e3f5`.
The builder verifies that checksum and reads explicit OSIS `w` boundaries. Notes and headings
are excluded; verse start/end milestones are paired. No backward or forward tag expansion remains.
Translator-supplied `transChange type="added"` text is excluded from links and occurrence indexes.

CrossWire Bible Society holds copyright in the markup and its `kjv.conf` grants use of the text
for any purpose. Preserve that attribution and consult the upstream license declaration at the
pinned revision. The separate lexicon remains the existing merged dictionary from
`openscriptures/strongs` and supplemental `kaiserlik/kjv` lexicon fields; this change replaces
English word links, not dictionary definitions.

Against the current `aruljohn/Bible-kjv` server wording, 30,247 verses match and 855 are rejected.
Case/punctuation may differ, but the entire word sequence must match; differences such as
"firstborn" versus "first born" cause rejection. No server Scripture text is replaced.
All rejected references and source metadata are recorded in `packages/backend/data/strongs/kjv-source.json`.

This is a more complete, explicitly bounded source, not a guarantee of linguistic correctness.
[CrossWire's roadmap](https://wiki.crosswire.org/CrossWire_KJV#Road_map) acknowledges inherited
backward-greedy OT word groups and planned corrections. CrossWire groups H853 and H1254 on
"created" in Genesis 1:1; the user's BLB screenshots show H1254 on created and the first H853
as a separate original-language row without English text. We preserve and disclose that source
difference rather than invent an exception from one screenshot. This output is lexicon links,
not a complete original-word inventory or BLB-equivalent interlinear. Counts remain counts of
linked verses, not a complete original-language concordance.
