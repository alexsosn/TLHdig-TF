# Known issues in `tf/0.5.0`

Current pre-alpha integration prototype, based on TLHdig Beta 0.4 (DOI 10.5281/zenodo.24373727).
Do not use as the sole basis for research conclusions. Generated reports are authoritative.

## Current artifact

- 24,131 source XML files; 24,128 converted documents;
- 3 exclusions (2 malformed XML, 1 encrypted);
- 8,436,290 TF nodes in total;
- 667,772 editorial clusters and 16,249 lex nodes;
- 3,069,544 of 3,452,128 signs carrying `cu_sign` (88.9%).

See [census](reports/census.md), [structure](reports/structure.md) and
[alignment](reports/alignment.md).

## Source coverage and repairs

The active exclusion ledger names KBo 36.44, KBo 41.208+ and encrypted KUB 37.25.
Twenty source files have hash-bound syntax repairs. The raw source is immutable.
Two retained legacy crossing repairs (KUB 33.98 and KUB 12.24) remain in
`programs/known_lossy.txt`; the current sign round-trip reports zero filtered
loss, but the boundary interpretation is not thereby proven. AT 454 remains
the one document on the Contract A exception ledger. Strict word-span verification skips 30 words under the known-lossy policy and 832 words under the AT 454 exception; all eight separately reviewed repaired intervals pass. The current structure census has no top-level word deficit. See
[Contract A](reports/contract_a_graph.md) for precise checked/skipped counts;
eight other repaired source intervals are verified individually, not exempted.
The previous Beta 0.3 crossing-tag and exception census reports are historical.
Nested source word boundaries and unwrapped readings still need scholarly review.

**Readings outside `<w>` (#158).** The converter reads transliteration only from
`<w>` elements. Nine documents whose source has no `<w>` at all, each inspected
on its own bytes, are converted from source as `inferred=1` words: 879 signs
on 125 lines (KBo 31.40, KBo 28.72, 28.76, 28.78, 28.79, KUB 12.37,
DBH 46/2.116, KBo 19.88, KBo 8.25). Upstream declares KBo 28.72, 28.76,
28.78 and 28.79 Hittite (`xml:lang` and every `lg` are `Hit`), although they
are Akkadian letters and their 60 siblings in CTH 208 declare `Akk`; the
conversion copies the source value, so their 489 signs answer `lang=Hit`
queries. Exclude them from Hittite counts. **221 lines in 75 other documents still
have readable text outside every `<w>` that is not in the graph**; those
lines hold only what their `<w>` elements carry, or a technical anchor. They
include six further documents with no `<w>` whose shape differs (Or. 95_3,
KBo 7.20, HT 20, DAAM 2.2, KBo 28.140, EBo 1138), and single lines where the
source leaves part or all of a line unwrapped inside `<P___Standard>` (e.g.
KBo 13.67 Vs. 13′, VBoT 83 rev. 2′, KUB 57.68 rev., KBo 43.66+ colophon). The
line-level `cu` of those lines shows the missing signs. See
[the research note](docs/research-plan-unwrapped-source-158.md#beta-04-source-inventory).

## Addressing

164 raw docid values are shared by multiple records; 27 lookup-key collisions
involve distinct raw docids. Retain `src_file` alongside citation labels.
Some lines lack usable headings: the census section probe is not an exhaustive
line-address validation. Upstream links must fail closed on ambiguous identities.

## Morphology and editorial annotation

There are 998 incomplete source analysis records after attested normalization
and 47 dangling first selectors. Preserve their raw values and uncertainty;
do not infer an unattested selection. Run `python programs/check_morph.py` locally for per-record diagnostics (generated TSV is not committed).
Effective `sign.lang` is a source-faithful label, not a validated language classification: 2,264 signs carry nine noncanonical source values (including `ign`, `Lin` and escaped markup). See [#177](https://github.com/alexsosn/TLHdig-TF/issues/177) before aggregating language statistics. No speculative alias mapping is applied.
New `lineexpl` nodes are editorial labels, not readings or footnotes. Each sits on its own empty anchor slot (`anchor=1`) at its source position. Like the corpus's other technical anchors, those slots are included in the `sign` slot count above, and an anchor inside damage carries `missing=1` and counts toward the cluster's `width`: three marker-only explanations in KUB 50.123 form lacunae whose only slot is the anchor. Exclude `anchor=1` slots when counting signs read or damaged.
Some header data remain explicitly unpreserved (see [tag inventory](reports/tags.md)).
Raw-only element declarations do not guarantee that markup outside words survives
in sign-level provenance. Use immutable source XML for exact evidence.

## Cuneiform alignment and PUA

**3,069,544 / 3,452,128 signs (88.9%)** have `cu_sign`.
**43,837 of the 413,076 lines** with cuneiform are unaligned.
Consult [alignment](reports/alignment.md) and [external sign references](reports/signrefs.md)
for precision and mechanism caveats. Missing `cu_sign` does not mean no tablet sign.
3,793 private-use occurrences are preserved in line strings: 1,000 mapped
by pinned evidence, 2,793 unresolved, including new U+100004. No speculative mapping
is assigned. `cu_pua_unmapped` records unresolved counts.

## Validation

A green BUILD-MANIFEST proves current inputs, executable/config identity and
generated output passed the required gates. It does not resolve scholarly uncertainty
or declared exceptions. See [release procedure](docs/RELEASE.md) and
[quality manual](docs/quality.md). The optional provenance module is not loaded by
default. Prior versions and their reports remain in Git history; node numbers
and source paths are not promised stable across source revisions.
