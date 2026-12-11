# Translation alignment investigation

September 5, 2026. Research only. None of these sources has been adopted into
the production backend. The uncommitted CrossWire experiment is not an accepted
replacement for the original KJV dataset.

## What BLB actually provides

Opened the ESV interlinear for Genesis 1:1 and John 3:16 in the browser. Both
tables explicitly said they display NASB text. The surrounding chapter is ESV.
BLB's Android documentation lists KJV, NASB95, NASB20, and LSB among the English
translations with Strong's data; it does not list ESV, NIV, or NKJV.

- [ESV page with NASB interlinear](https://www.blueletterbible.org/esv/jhn/3/16/t_conc_1000016)
- [BLB supported Strong's translations](https://www.blueletterbible.org/android/man04_2.cfm)
- [BLB Hebrew remapping project](https://blogs.blueletterbible.org/blb/2024/03/08/remapped-hebrew-data/)

BLB remains the user's named verification reference. Additional verification
references for the other translations are awaiting the user's preference.
Do not call NASB rows an ESV benchmark just because the URL contains `/esv/`.

## A usable starting point: Bible Tags

[Bible Tags](https://bibletags.org/details) publishes downloadable alignment
records and the code that creates automatic matches. Its downloads are licensed
under MIT; that does not grant rights to the Bible translations themselves.

The actual downloaded records, rather than cached website statistics, contained:

| Translation | Confirmed records | Unconfirmed records | Automatic records | Empty records |
| --- | ---: | ---: | ---: | ---: |
| KJV | 0 | 72 | 31,126 | 20 |
| ESV | 829 | 13,805 | 16,526 | 60 |
| NASB | 63 | 1,026 | 30,081 | 36 |
| NIV 2011 | 0 | 56 | 31,010 | 137 |

These are not completeness or accuracy percentages. Automatic records can
contain only a few links, and ESV includes multiple text fingerprints at some
references. Verse counts also reflect the source's versification conventions.
NKJV is not in the English downloads list inspected.

Download entry point: <https://downloads.bibletags.org/languages/eng.html>

Each tag stores lists of target word positions and original word occurrence IDs.
Hebrew IDs also identify the word part, so a prefix can be distinguished from
its noun or verb. Empty source lists and empty target lists are explicit.
The source records include a text fingerprint and confirmation status.

The upstream [automatic matching code](https://github.com/educational-resources-and-services/bibletags-data/blob/c8eb5d3f14709456e4883ca389fc9dc496c6350b/src/calculateTagSets.js)
uses existing human tags, English word/context hashes, original lexical tags,
morphology, and relative positions. It supports links spanning multiple words.
There is a documented limitation for transferring multiword tags on one of its
word-hash submission paths. Reusing this code requires checking that path rather
than assuming phrase support is complete.

## What was verified

`packages/backend/scripts/audit-alignment-sources.py` downloads all four tag
sets, records SHA-256 fingerprints, resolves Genesis word IDs against a pinned
Hebrew source, checks the KJV text fingerprint, and compares with BLB rows
inspected in the browser. It does not import into Convex.

```bash
python packages/backend/scripts/audit-alignment-sources.py \
  --output /tmp/alignment-audit.json
```

The retained summary is [alignment-source-audit.json](alignment-source-audit.json).
The full runtime output also includes the decoded word/part links.

For KJV Genesis 1:1–3, after collapsing word parts to the parent word's Strong's
code for comparison, there were 41 linked-word agreements, one shared unlinked
translator-supplied word, and eight differences. Five differences are unlinked
instances of `the`. Three attach `of` to the preceding Hebrew construct noun
instead of BLB's following phrase. These differences remain recorded, not
silently treated as matches. Genesis 1:3 matches on all 11 English words.

The previously troublesome ending words are present: earth H776, waters H4325,
and light H216. Created has H1254 without the unrelated object-marker tag, and
the two instances of upon have H5921. The final `and there was` has H1961.
This is a three-verse feasibility check, not a Bible-wide accuracy measurement.

The audit preserves discontiguous many-to-many groups and explicit nulls.
Execution checks exercised invalid target positions, invalid original word
parts, changed-text rejection, and removal of specified translator-supplied
positions. Its English tokenizer is deliberately limited to the pilot texts.
A production importer must use the upstream per-version tokenizer and add a
full text fingerprint after resolving the upstream short compatibility hash.

## Other useful sources and their limits

- [STEP TTESV](https://github.com/STEPBible/STEPBible-Data/tree/master/Tagged-Bibles)
  provides actual ESV word positions and Strong's tags without the ESV text.
  The file's own license is **CC BY-NC 4.0**, despite the repository's broader
  CC BY heading. It targets ESV 2011/2016, uses a significant-word tagging
  convention, and acknowledges CrossWire ancestry with substantial changes.
  It cannot be assumed to fit ESV 2025 or to be fully independent of CrossWire.
- [Lockman's NASB tagging](https://www.stepbible.org/version.jsp?version=NASB2020)
  exists and is used by STEP. Rights to that tagging are separate from the
  freely available STEP datasets and from our chapter-text API access.
- [Clear/Biblica alignments](https://github.com/Clear-Bible/Alignments) publish
  BSB and YLT English alignments plus several other languages. They can supply
  training and evaluation examples, but are not direct NIV or NKJV alignments.
- [Berean translation tables](https://berean.bible/downloads.htm) provide another
  openly available set of original-language and English translation data.
- [Logos NKJV reverse interlinear](https://www.logos.com/product/154030/the-new-king-james-version-with-reverse-interlinear)
  establishes that an NKJV reference exists. Buying access would not itself
  establish permission to redistribute its alignment database.

## Plausible implementation for all app translations

Use a shared inventory of original **word occurrences and word parts**, with
edition/variant membership. Attach separate phrase alignments for each exact
English edition. A dictionary number alone cannot distinguish repeated words.

1. Import usable existing links from Bible Tags and translation-specific
   sources, preserving provenance and confidence. Keep English text with its
   existing licensed provider; persist only links and fingerprints on the server.
2. Generate missing links using the original words, morphology, context, and
   existing aligned translations. Bible Tags supplies working transfer code;
   [SIL's alignment tools](https://github.com/sillsdev/silnlp) and
   [Eflomal](https://github.com/robertostling/eflomal) provide another candidate
   generation route. Target positions must be computed for each translation.
3. Preserve phrase-to-phrase and discontiguous links. Keep untranslated
   original words, supplied English words, and unknown alignments distinct.
   Translator-supplied italics stay visible but receive no original-language link.
4. Evaluate generated candidates against held-out trusted passages that were
   not used to create the candidates. Check both original occurrence IDs and
   Strong's codes. Normalize spelling/punctuation and split/join spellings for
   comparison without altering the displayed Bible text.
5. Include prose, poetry, repeated words, idioms, negation, supplied italics,
   alternate readings, verse boundaries, and changed edition text in the
   benchmark. Report precision, missing links, and exact phrase disagreements
   separately. Three Genesis verses cannot establish an acceptable threshold.
6. Retain unresolved cases for review. Agreement between two related datasets
   or a model's own confidence is not independent verification. ESV/NIV/NKJV
   require translation-appropriate trusted references beyond BLB's NASB table.

This makes support for all five app translations plausible. It does not yet
establish complete, verified links for all five, or authorize deploying guesses.
