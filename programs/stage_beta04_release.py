"""One-time branch migration. Never publishes, never changes main.
Run from the checkout before the release build; commit inputs before validation.
"""
from pathlib import Path
import hashlib
import re
import shutil
import subprocess
import sys

import yaml

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "programs"
OLD = "0.4.0"
NEW = "0.5.0"


def edit(rel, replacements):
    path = ROOT / rel
    text = path.read_text(encoding="utf8")
    for old, new in replacements:
        if old not in text:
            raise ValueError(f"{rel}: missing expected migration anchor {old!r}")
        text = text.replace(old, new)
    path.write_text(text, encoding="utf8")


def historical_fixtures():
    old = ROOT / "corpus" / "TLHdig-0.3"
    fixture = P / "tests/fixtures/beta03"
    target = fixture / "corpus"
    if not old.is_dir() or target.exists():
        raise ValueError("unexpected historical source state")
    patches = yaml.safe_load((fixture / "patches.yaml").read_text(encoding="utf8"))
    keep = set(patches)
    keep.update(line.partition("\t")[0] for line in (P/"shard.txt").read_text(encoding="utf8").splitlines()
                if line.strip() and not line.startswith("#"))
    tests = []
    for path in sorted((P/"tests").glob("test_*.py")):
        text = path.read_text(encoding="utf8")
        if "TLHdig-0.3" not in text:
            continue
        tests.append(path.name)
        for rel in re.findall(r'["\x27](CTH [^"\x27\n]+?\.xml)["\x27]', text):
            if (old/rel).is_file():
                keep.add(rel)
        # Exact historical fixtures, no dependency on a second corpus root.
        text = text.replace("ROOT / 'corpus' / 'TLHdig-0.3'", "ROOT / 'programs/tests/fixtures/beta03/corpus'")
        text = text.replace("CORPUS.parent / 'TLHdig-0.3'", "PATCHES.parent / 'tests/fixtures/beta03/corpus'")
        path.write_text(text, encoding="utf8")
    assert set(tests) == {"test_nested_word_159.py", "test_prepared_source.py",
                          "test_source_recovery_inventory.py", "test_repair.py",
                          "test_shard.py"}, tests
    # Source attribution accompanies the immutable CC-BY-4.0 fixtures.
    for rel in ("LICENSE", "ATTRIBUTION.md"):
        if (old/rel).is_file():
            keep.add(rel)
    assert 170 <= len(keep) <= 400, len(keep)
    manifest = []
    for rel in sorted(keep):
        src, dst = old/rel, target/rel
        assert src.is_file(), rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        digest = hashlib.sha256(src.read_bytes()).hexdigest()
        assert hashlib.sha256(dst.read_bytes()).hexdigest() == digest
        manifest.append(f"{digest}  {rel}")
    (fixture/"source.sha256").write_text("\n".join(manifest)+"\n", encoding="utf8")
    (fixture/"README.md").write_text(
        "# Historical TLHdig Beta 0.3 test fixtures\n\n"
        "Immutable source samples from DOI 10.5281/zenodo.20328284, CC-BY-4.0, "
        "Müller, Prechel, Rieken and Schwemer. Retained only to reproduce prior "
        "repair, source-recovery and adversarial shard tests. Not an active corpus. "
        "source.sha256 inventories every retained byte-exact file.\n", encoding="utf8")
    shutil.rmtree(old)
    print("Preserved",len(keep),"historical source fixtures; tests:",tests)


def main():
    if 'TF_VERSION = "0.4.0"' not in (P/"tlhdig/__init__.py").read_text():
        raise ValueError("expected pre-migration version")
    edit("programs/tlhdig/__init__.py", [('TF_VERSION = "0.4.0"', 'TF_VERSION = "0.5.0"')])
    edit("app/config.yaml", [('version: "0.4.0"', 'version: "0.5.0"'),
                             ('10.5281/zenodo.20328284','10.5281/zenodo.24373727'),
                             ('  note:\n', '  lineexpl:\n    label: "{line_explanation}"\n    hidden: true\n\n  note:\n')])
    # Current-facing documentation only. Historical research reports remain unchanged.
    import runpy
    current_facing = runpy.run_path(str(P/'tests/test_install_contract.py'))['CURRENT_FACING']
    for rel in current_facing:
        if rel in ("app/config.yaml", "KNOWN-ISSUES.md", ".github/workflows/ci.yml"):
            continue
        path = ROOT / rel
        text = path.read_text(encoding="utf8")
        text = text.replace("0.4.0", "0.5.0")
        text = text.replace("10.5281/zenodo.20328284","10.5281/zenodo.24373727")
        text = text.replace("TLHdig Beta 0.3 on Zenodo","TLHdig Beta 0.4 on Zenodo")
        text = text.replace("TLHdig 0.3 (Thesaurus","TLHdig 0.4 (Thesaurus")
        text = text.replace("Beta Version 0.3","Beta Version 0.4")
        path.write_text(text,encoding="utf8")
    # Keep historical measurements explicitly historical, never re-label a measured run.
    edit("docs/install.md", [
        ("verified this exact published release", "verified the earlier TF 0.4.0 release"),
        ("asset named `tf-0.5.0.zip` as a single ~127 MB download.", "asset named `tf-0.5.0.zip` as a single download. The earlier 0.4.0 ZIP was ~127 MB."),
        ("The clone is roughly 400 MB for `tf/0.5.0` plus the pinned source corpus.", "The clone includes the current TF artifact and the pinned source corpus; Git history may increase transfer size."),
        ("Agora does a sparse git checkout of the registry's `tf_path` from the upstream default", "Agora requires its registry entry to be updated to `tf/0.5.0` for this release. It does a sparse git checkout of the registry's `tf_path` from the upstream default"),
        ("so it always follows\nthe current artifact", "so it follows the artifact at that configured path"),
    ])
    edit("docs/AGORA-INTEGRATION.md", [
        ("The current Agora registry intentionally leaves", "The required registry entry for TF 0.5.0 leaves"),
        ("141 values", "164 values"),
        ("52 files do not parse, and 74\n  crossing-tag repairs are unreviewed.", "two files do not parse and one is encrypted; retained boundary repairs still need specialist review."),
    ])
    edit("docs/data-model.md", [
        ("docgroup note joinstmt -->","docgroup note joinstmt lineexpl -->"),
        ("See [Editorial markup]", "`lineexpl` nodes preserve source `AO:LineNrExpl` text and source order separately from readings and footnotes. Their adjacent slot is an anchor, not proof of line ownership; optional `src_span` points into the source.\n\nSee [Editorial markup]"),
    ])
    edit("docs/editorial.md", [("# Editorial markup", "# Editorial markup\n\nBeta 0.4 adds `lineexpl` nodes for editorial line-number explanations. Query `line_explanation` and `order`; the optional provenance interval locates the original element. Slot containment is only an adjacent anchor, not a claim that the explanation belongs to that word. Uppercase `Colon` history events retain their original case, editor and date.")])
    edit("docs/browser.md", [
        ("The app identity, version `0.4.0`", "The earlier app identity, version `0.4.0`"),
        ("| Current artifact | TF 0.4.0 |", "| Historical measured artifact | TF 0.4.0 |"),
        ('TF = Fabric(locations="tf/0.4.0")','TF = Fabric(locations="tf/0.5.0")'),
        ("downloadable `tf-0.4.0.zip` matches", "downloadable `tf-0.5.0.zip` matches"),
        ("The published ZIP and latest-release identity were verified after the", "The historical 0.4.0 ZIP and latest-release identity were verified after the"),
        ("`tf/0.4.0` tree can be rebuilt", "`tf/0.5.0` tree can be rebuilt"),
    ])
    edit("README.md", [
        ("3,025,108 of 3,386,368 signs (89.3%)","3,068,784 of 3,451,459 signs (88.9%)"),
        ("**74 crossing-tag repairs** in 62 source files still require Hittitological review;", "retained crossing-tag repairs still require Hittitological review;"),
        ("53 source files are excluded from conversion (52 unparseable, 1 encrypted);","3 source files are excluded from conversion (2 unparseable, 1 encrypted);"),
        ("141 values occur","164 values occur"),
        ("on 89.3% of sign slots","on 88.9% of sign slots"),
        ("3,386,368","3,451,459"),("1,234,821","1,262,531"),("1,626,939","1,639,714"),
        ("656,389","667,772"),("412,637","418,996"),("15,847","16,249"),
        ("23,884","24,128"),("8,285,942","8,435,269"),("123 node features","124 node features"),
        ("23,937 XML files","24,131 XML files"),
        ("74 structural XML repairs await specialist review and are catalogued individually in\n  [`reports/crossing-tag-review.md`](reports/crossing-tag-review.md).","Retained structural XML repairs await specialist review; see the active repair manifest and [KNOWN-ISSUES.md](KNOWN-ISSUES.md). The earlier crossing-tag report is historical."),
        (" `note`, `edit` and `docgroup`", " `note`, `edit`, `lineexpl` and `docgroup`"),
    ])
    # The current-state register replaces stale numeric assertions and explicitly
    # separates unresolved defects from verified invariants.
    (ROOT/"KNOWN-ISSUES.md").write_text("""# Known issues in `tf/0.5.0`

Current pre-alpha integration prototype, based on TLHdig Beta 0.4 (DOI 10.5281/zenodo.24373727).
Do not use as the sole basis for research conclusions. Generated reports are authoritative.

## Current artifact

- 24,131 source XML files; 24,128 converted documents;
- 3 exclusions (2 malformed XML, 1 encrypted);
- 8,435,269 TF nodes in total;
- 667,772 editorial clusters and 16,249 lex nodes;
- 3,068,784 of 3,451,459 signs carrying `cu_sign` (88.9%).

See [census](reports/census.md), [structure](reports/structure.md) and
[alignment](reports/alignment.md).

## Source coverage and repairs

The active exclusion ledger names KBo 36.44, KBo 41.208+ and encrypted KUB 37.25.
Twenty source files have hash-bound syntax repairs. The raw source is immutable.
Two retained legacy crossing repairs (KUB 33.98 and KUB 12.24) remain in
`programs/known_lossy.txt`; the current sign round-trip reports zero filtered
loss, but the boundary interpretation is not thereby proven. AT 454 remains
the one document on the Contract A exception ledger. See
[Contract A](reports/contract_a_graph.md) for precise checked/skipped counts;
eight other repaired source intervals are verified individually, not exempted.
The previous Beta 0.3 crossing-tag and exception census reports are historical.
Nested source word boundaries and unwrapped readings still need scholarly review.
Only the explicitly modeled source-backed unwrapped pilot is promoted to words.

## Addressing

164 raw docid values are shared by multiple records; 27 lookup-key collisions
involve distinct raw docids. Retain `src_file` alongside citation labels.
Some lines lack usable headings: the census section probe is not an exhaustive
line-address validation. Upstream links must fail closed on ambiguous identities.

## Morphology and editorial annotation

There are 998 incomplete source analysis records after attested normalization
and 47 dangling first selectors. Preserve their raw values and uncertainty;
do not infer an unattested selection. See [morphology diagnostics](reports/morph_parse.tsv).
New `lineexpl` nodes are adjacent editorial anchors, not readings or footnotes.
Some header data remain explicitly unpreserved (see [tag inventory](reports/tags.md)).
Raw-only element declarations do not guarantee that markup outside words survives
in sign-level provenance. Use immutable source XML for exact evidence.

## Cuneiform alignment and PUA

**3,068,784 / 3,451,459 signs (88.9%)** have `cu_sign`.
**43,950 of the 413,076 lines** with cuneiform are unaligned.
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
""", encoding="utf8")
    edit("programs/tests/test_docs_manual.py", [(
        'assert f"**{level_zero.group(1)} of the 407,950 lines" in known_issues',
        'level_total = sum(int(n.replace(",", "")) for n in re.findall(r"^\\| [0-4] \\| [^|]+ \\| ([\\d,]+) \\|", alignment, re.M))\n    assert f"**{level_zero.group(1)} of the {level_total:,} lines" in known_issues'
    )])
    for rel in ("test_release_version.py","test_clean_current_output.py",
                "test_sign_language_current_integration.py","test_retired_release_machinery.py",
                "test_browser_product_smoke.py","test_cold_user_product_smoke.py",
                "test_docs_review_regressions.py"):
        path = P/"tests"/rel
        text = path.read_text(encoding="utf8")
        # Keep the plan's explicitly historical 0.4.0 assertion.
        text = text.replace("0.4.0","0.5.0")
        if rel == "test_release_version.py":
            text = text.replace("| language on the sign | `sign.lang` | done in `tf/0.5.0`",
                                "| language on the sign | `sign.lang` | done in `tf/0.4.0`")
        path.write_text(text,encoding="utf8")
    ci = ROOT / ".github/workflows/ci.yml"
    text = ci.read_text(encoding="utf8")
    marker = "  # Temporary #174 diagnostic job."
    assert marker in text
    text = text.split(marker,1)[0].rstrip()+"\n"
    text = text.replace("--expect-duplicate-count 141 --expect-normalization-only-collision-count 25",
                        "--expect-duplicate-count 164 --expect-normalization-only-collision-count 27")
    # For a version-changing PR, public acquisition must still be checked
    # against the deployed default branch, not an unpublished candidate.
    old = "        run: python programs/check_distribution.py --mode ordinary"
    assert old in text
    text = text.replace(old, """        run: |
          git fetch --depth=1 origin main
          deployed=$(git show FETCH_HEAD:app/config.yaml | python -c 'import sys,yaml; print(yaml.safe_load(sys.stdin)["provenanceSpec"]["version"])')
          python programs/check_distribution.py --mode ordinary --tf-version "$deployed" """.rstrip())
    ci.write_text(text, encoding="utf8")
    historical_fixtures()
    for path in (ROOT/"tf"/OLD, ROOT/"tf-provenance"/OLD):
        if not path.is_dir():
            raise ValueError(f"missing historical artifact {path}")
        shutil.rmtree(path)
    print("Prepared version",NEW,"without building or publishing")


if __name__ == "__main__":
    main()
