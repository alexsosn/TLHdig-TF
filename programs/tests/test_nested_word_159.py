"""Source-grounded RED gates for #159: malformed word ancestors across <lb>.

These tests use the pinned immutable KBo 41.49+ and its checked patch manifest.
The failing TF query intentionally precedes any production repair change.
"""
from collections import Counter
from pathlib import Path
import re
import sys

import lxml.etree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tlhdig import convert, repair, signs, source
from tlhdig.paths import CORPUS as ACTIVE_CORPUS, PATCHES as ACTIVE_PATCHES, ROOT

# Historical malformed source remains a regression fixture, not current corpus policy.
CORPUS = ROOT / 'programs/tests/fixtures/beta03/corpus'
PATCHES = ROOT / 'programs/tests/fixtures/beta03/patches.yaml'

REL = "CTH 479_XML_BESRIT/KBo 41.49+.xml"
LINE = "{€1+2+3} Rs. III 2/2′"
WORD = "pé-e-da-an-zi"


def _source():
    return (CORPUS / REL).read_bytes()


def _repaired():
    original = _source()
    entry = repair.read_manifest(PATCHES)[REL]
    assert repair.sha256(original) == entry[0]
    assert len(entry[1]) == 14
    # Every change is a unique, immutable-source line label. A closure is
    # inserted before that exact <lb>; no source characters are rewritten.
    assert all(p.new == b"</w>" + p.old for p in entry[1])
    assert all(original.count(p.old) == 1 for p in entry[1])
    assert all(p.old.startswith(b'<lb txtid="KBo 41.49+" lnr="')
               for p in entry[1])
    repaired = repair.apply(original, entry[1], expect_sha=entry[0])
    assert repair.parses(repaired)
    return repaired


def test_immutable_word_imbalance_is_marker_only_and_aligned_to_source_lines():
    """Research control: exact evidence for closing a subset of *source* word opens."""
    original = _source()
    assert len(re.findall(rb"<w(?:\s|>)", original)) == 288
    assert original.count(b"</w>") == 274
    assert len(re.findall(rb"<lb(?:\s|>)", original)) == 84
    stack = []
    line_depth = Counter()
    for m in re.finditer(rb"<w(?:\s[^>]*)?>|</w>|<lb\s[^>]*?/>", original):
        raw = m.group()
        if raw.startswith(b"<w"):
            stack.append(m.start())
        elif raw.startswith(b"</w"):
            assert stack
            stack.pop()
        else:
            line_depth[len(stack)] += 1
    assert len(stack) == 14
    assert line_depth[0] == 1
    assert sum(n for depth, n in line_depth.items() if depth) == 83
    assert max(line_depth) == 14
    for p in stack:
        following = original[p:]
        assert following.startswith(b"<w><del_in/><del_fin/>")
        lb = following.index(b"<lb")
        # The crossing wrapper contains no transliteration readings before lb.
        before_line = following[:lb]
        assert not any(tok.sym and tok.type not in ("empty", "unknown", "ellipsis")
                       for tok in signs.tokenise_word(
                           before_line[len(b"<w>"):]
                       )), before_line[:100]


def test_hash_pinned_repair_recovers_source_word_parentage_without_fabrication():
    repaired = _repaired()
    root = ET.fromstring(repaired)
    lines = root.findall(".//lb")
    assert len(lines) == 84
    target = next(n for n in lines if n.get("lnr") == LINE)
    children = list(target.itersiblings())
    # The immediately following literal <w> belongs to this line. The
    # source-end-only patch incorrectly nested it under a marker-only <w>;
    # the reviewed earlier closure restores this literal word's parentage.
    word = next(n for n in children if n.tag == "w")
    assert word.text == WORD
    assert not any(a.tag == "w" for a in word.iterancestors())
    sign_sequence = [t.sym for t in signs.tokenise_word(WORD.encode("utf8"))]
    assert sign_sequence == ["pé", "e", "da", "an", "zi"]
    assert b"<w>p\xc3\xa9-e-da-an-zi</w>" in repaired
    # This test detects source drift while showing the current XML repair parses.
    assert source.scan(repaired)


def test_original_source_byte_coordinates_survive_relocated_closures():
    """Synthetic closing tags may not corrupt following literal word source spans."""
    original = _source()
    entry = repair.read_manifest(PATCHES)[REL]
    mapped = repair.OffsetMap(original, entry[1])
    rewritten = repair.apply(original, entry[1], expect_sha=entry[0])
    assert mapped.changed
    original_word = "<w>pé-e-da-an-zi</w>".encode("utf8")
    p = original.index(original_word)
    r = rewritten.index(original_word)
    assert mapped.is_exact(r) and mapped.is_exact(r + len(original_word) - 1)
    assert mapped.span_to_original(r, r + len(original_word)) == (
        p, p + len(original_word)
    )
    assert rewritten.count(original_word) == original.count(original_word) == 1


def test_recover_attested_peda_anzi_in_real_text_fabric_line(tmp_path):
    """RED: current nested-word skip loses every actual sign on this source line."""
    from tf.fabric import Fabric

    patches = repair.read_manifest(PATCHES)
    ledger = convert.Ledger()
    out = tmp_path / "tf"
    result = convert.build(
        CORPUS, out,
        files=[CORPUS / REL],
        patches={REL: patches[REL]},
        ledger=ledger,
        load=False,
    )
    assert result and ledger.converted == 1
    assert ledger.marker_src, "source marker ledger must not be vacuous"
    assert ledger.marker_src == ledger.marker_fed == ledger.marker_out
    assert ledger.marker_lost == []
    tf = Fabric(locations=str(out), silent="deep")
    api = tf.load("otype oslots lnr sym", silent="deep")
    assert api not in (False, None)
    F, L = api.F, api.L
    matches = [line for line in F.otype.s("line") if F.lnr.v(line) == LINE]
    assert len(matches) == 1
    got = [F.sym.v(sign) for sign in L.d(matches[0], otype="sign")]
    expected = ["pé", "e", "da", "an", "zi"]
    assert got == expected, {
        "source_file": REL,
        "line": LINE,
        "source_readings": expected,
        "actual_TF": got,
    }


    # Independently reconstruct the entire document's lexical sign sequence
    # from source byte spans and source line boundaries, without using TF
    # grouping or relying on @cu. This detects duplicate outer-word payloads,
    # lost later lines, and accidental relocation across a line break.
    repaired = _repaired()
    spans = source.scan(repaired)
    lbs = [sp for sp in spans if sp.tag == "lb"]
    words = [sp for sp in spans if sp.tag == "w"]
    assert len(lbs) == len(F.otype.s("line")) == 84
    assert len(words) == 288
    assert len(F.otype.s("word")) + len(F.otype.s("layout")) == len(words)
    by_source = {}
    for index, lb in enumerate(lbs):
        end = lbs[index + 1].outer_start if index + 1 < len(lbs) else len(repaired)
        readings = [
            t.sym
            for w in words if lb.outer_end <= w.outer_start < end
            for t in signs.tokenise_word(source.inner_bytes(repaired, w))
            if t.type != "empty"
        ]
        by_source[lb.attrs["lnr"]] = readings
    assert len(by_source) == 84
    by_graph = {
        F.lnr.v(line): [
            F.sym.v(sign) for sign in L.d(line, otype="sign")
            if F.sym.v(sign)
        ]
        for line in F.otype.s("line")
    }
    assert by_graph == by_source, {
        k: (by_source.get(k), by_graph.get(k))
        for k in by_source if by_source.get(k) != by_graph.get(k)
    }
    assert len(F.otype.s("note")) == len(ET.fromstring(repaired).findall(".//note"))


def test_genuine_same_line_nested_word_is_not_repaired_as_cross_line_damage():
    xml = b"<text><lb lnr='1'/><w><sGr>LUGAL</sGr><w>ki</w></w></text>"
    root = ET.fromstring(xml)
    assert len(root.findall(".//w")) == 2
    assert root.findall(".//w")[0].find("w").text == "ki"
    assert repair.parses(xml)
    assert b"</w>" in xml
    assert b"<lb" in xml


def test_relocated_closes_preserve_all_unchanged_lb_source_coordinates():
    """RED #159: source <lb> bytes are unchanged despite prefixed synthetic closes.

    OffsetMap currently treats the whole original <lb> as rewritten because
    the declarative patch prepends </w> to the literal tag. A scholarly
    source-byte span must still point to the exact original <lb> bytes.
    """
    original = _source()
    sha, patches = repair.read_manifest(PATCHES)[REL]
    assert len(patches) == 14
    rebuilt = repair.apply(original, patches, expect_sha=sha)
    offsets = repair.OffsetMap(original, patches)
    for p in patches:
        assert p.new == b"</w>" + p.old
        assert original.count(p.old) == rebuilt.count(p.old) == 1
        a = original.index(p.old)
        b = rebuilt.index(p.old)
        assert not offsets.is_exact(b - 1), "the synthetic closing tag must remain synthetic"
        assert offsets.is_exact(b), "the unchanged <lb> start must remain exact"
        assert offsets.is_exact(b + len(p.old) - 1), "the unchanged <lb> end must remain exact"
        assert offsets.span_to_original(b, b + len(p.old)) == (a, a + len(p.old))
def test_fourteenth_wrapper_preserves_note_57_and_gap_provenance():
    """The final malformed word is editorial, not a word to relocate blindly."""
    original = _source()
    repaired = _repaired()
    sha, patches = repair.read_manifest(PATCHES)[REL]
    offsets = repair.OffsetMap(original, patches)
    root = ET.fromstring(repaired)
    note = root.xpath(".//note[@n='57']")
    assert len(note) == 1
    wrapper = note[0].getparent()
    assert wrapper.tag == "w"
    assert wrapper.find("gap") is not None
    assert wrapper.find("gap").get("c") == "(Text bricht ab)"
    assert wrapper.getnext().tag == "lb"
    assert wrapper.getnext().get("lnr") == "{€4} Rs. IV 1′"
    assert wrapper.getparent().tag == "text"
    # The existing gap and note belong to the preceding line; the new tag
    # must be the only inserted bytes before the following, attested line.
    for marker in (b'<gap c="(Text bricht ab)"/>', b'<note n="57"'):
        before = original.index(marker)
        after = repaired.index(marker)
        assert offsets.is_exact(after)
        assert offsets.to_original(after) == before


def test_valid_nested_and_cross_line_words_never_trigger_source_repair(tmp_path):
    """Actual converter control: no source intervention on valid nested words."""
    from tf.fabric import Fabric

    data = ('''<?xml version="1.0" encoding="UTF-8"?>
<AOxml xmlns:AO="http://hethiter.net/ns/AO/1.0">
<AOHeader><docID>VALID 1</docID><meta/></AOHeader>
<body><div1 type="transliteration"><text xml:lang="Hit">
<AO:Manuscripts><AO:TxtPubl>VALID 1</AO:TxtPubl></AO:Manuscripts>
<lb txtid="VALID 1" lnr="Vs. I 1" lg="Hit" cu="𒀀"/>
<w trans="outer">lu<w trans="nested">ki</w>gal</w>
<lb txtid="VALID 1" lnr="Vs. I 2" lg="Hit"/>
<w trans="across">nu<lb txtid="VALID 1" lnr="Vs. I 3" lg="Hit"/>wa</w>
<w trans="ordinary">ta</w>
</text></div1></body></AOxml>''').encode("utf8")
    assert repair.parses(data)
    assert repair.apply(data, [], expect_sha=repair.sha256(data)) == data
    offsets = repair.OffsetMap(data, [])
    assert not offsets.changed
    assert offsets.span_to_original(0, len(data)) == (0, len(data))

    folder = tmp_path / "corpus" / "CTH 999_XML_TLH"
    folder.mkdir(parents=True)
    (folder / "VALID.xml").write_bytes(data)
    out = tmp_path / "tf"
    assert convert.build(folder.parent, out, load=False)
    tf = Fabric(locations=str(out), silent="deep")
    api = tf.load("otype oslots trans", silent="deep")
    assert api not in (False, None)
    words = [api.F.trans.v(n) for n in api.F.otype.s("word")]
    assert "outer" in words and "across" in words and "ordinary" in words
    assert "nested" not in words, "same-line nested source word must not duplicate TF words"


def test_recovered_word_overrides_are_exactly_15_explicit_source_words():
    """Research evidence: 74 signs move from inherited line scope to explicit word scope.

    Pinned XML already contains 12 Hurrian and 3 Luwian declarations. The 14
    marker-only unterminated ancestors incorrectly swallowed all of these
    words before #159. Their readings and language declarations are immutable.
    """
    repaired = _repaired()
    root = ET.fromstring(repaired)
    explicit = root.xpath(".//w[@lg]")
    assert len(explicit) == 15
    assert all(not any(p.tag == "w" for p in w.iterancestors()) for w in explicit)
    # Count readable source sign tokens, not estimated hyphen separators.
    tokens_by_lang = Counter()
    for sp in source.scan(repaired):
        if sp.tag != "w" or sp.attrs.get("lg") not in ("Hur", "Luw"):
            continue
        tokens_by_lang[sp.attrs["lg"]] += sum(
            token.type != "empty"
            for token in signs.tokenise_word(source.inner_bytes(repaired, sp))
        )
    assert tokens_by_lang == {"Hur": 63, "Luw": 11}
    assert sum(tokens_by_lang.values()) == 74


def test_beta04_upstream_fixed_word_boundaries_and_retains_attested_line(tmp_path):
    import hashlib
    from tf.fabric import Fabric
    raw = (ACTIVE_CORPUS / REL).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == "77275a168971b0d8c91eb2028eda33a8da38a7c4dde47f700bc1678517f11f47"
    assert REL not in repair.read_manifest(ACTIVE_PATCHES)
    root = ET.fromstring(raw)
    assert len(root.findall(".//w")) == 305
    assert len(root.findall(".//lb")) == 84
    assert not root.xpath("//w//w | //w//lb")
    label = " " + LINE
    lb = next(x for x in root.iter("lb") if x.get("lnr") == label)
    assert next(x for x in lb.itersiblings() if x.tag == "w").text == WORD
    out = tmp_path / "tf"
    ledger = convert.Ledger()
    assert convert.build(ACTIVE_CORPUS, out, files=[ACTIVE_CORPUS / REL], patches={}, ledger=ledger, load=False)
    assert ledger.converted == 1 and ledger.marker_src == ledger.marker_fed == ledger.marker_out
    api = Fabric(locations=str(out), silent="deep").load("otype oslots lnr sym", silent="deep")
    assert api
    lines = [n for n in api.F.otype.s("line") if api.F.lnr.v(n).strip() == LINE]
    assert len(lines) == 1
    assert [api.F.sym.v(n) for n in api.L.d(lines[0], otype="sign")] == ["pé", "e", "da", "an", "zi"]
