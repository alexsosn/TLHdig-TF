"""New Beta 0.4 editorial constructs must remain queryable without becoming signs."""
from pathlib import Path
import sys
from lxml import etree

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tlhdig import convert, repair, structure, tags
from tlhdig.paths import CORPUS, PATCHES

def test_new_header_and_body_declarations():
    assert tags.DESTINATION["LineNrExpl"] == "structure"
    assert tags.HEADER_DESTINATION["Colon"] == "edit"
    for pair in (("Colon","editor"),("Colon","date"),("join","comment"),
                 ("kolfot","comment"),("koltaf","comment"),("kor2","comment"),
                 ("val","comment")):
        assert tags.HEADER_ATTR_DESTINATION[pair] == "edit"


def test_editorial_explanations_are_not_readings_or_footnotes(tmp_path):
    root = tmp_path / "corpus" / "CTH 999_XML_TLH"
    root.mkdir(parents=True)
    raw = b'''<AOxml xmlns:AO="http://hethiter.net/ns/AO/1.0">
<AOHeader><docID>editorial</docID><meta><Colon editor="AB" date="2024-01-01"/>
<join editor="AB" comment="keep me"/></meta></AOHeader>
<body><div1><text xml:lang="Hit"><AO:Manuscripts><AO:TxtPubl>editorial</AO:TxtPubl></AO:Manuscripts>
<P___Standard><AO:LineNrExpl> "obv." </AO:LineNrExpl></P___Standard>
<lb lnr="Vs. I 1" cu="&#x12000;&#x12001;"/><w>a</w><AO:LineNrExpl>m<del_in/></AO:LineNrExpl><w>b<del_fin/></w>
<AO:LineNrExpl><laes_fin/></AO:LineNrExpl></text></div1></body></AOxml>'''
    (root/"editorial.xml").write_bytes(raw)
    api = convert.build(root.parent,tmp_path/"tf")
    assert api
    F = api.F
    nodes = sorted(F.otype.s("lineexpl"),key=F.order.v)
    assert len(nodes) == structure.count_document(raw)["lineexpl"] == 3
    assert [F.line_explanation.v(n) or "" for n in nodes] == [' "obv." ', "m", ""]
    assert [F.sym.v(s) for s in F.otype.s("sign") if not getattr(F,"anchor",None) or not F.anchor.v(s)] == ["a","b"]
    for node in nodes:
        a,b = map(int,F.src_span.v(node).split("-"))
        assert raw[a:b].startswith(b"<AO:LineNrExpl>")
        assert raw[a:b].endswith(b"</AO:LineNrExpl>")
    edits = {F.kind.v(n):n for n in F.otype.s("edit")}
    assert F.editor.v(edits["Colon"]) == "AB"
    assert F.date.v(edits["Colon"]) == "2024-01-01"
    assert F.comment.v(edits["join"]) == "keep me"


def test_real_beta04_line_explanation_nodes_and_markers(tmp_path):
    names = ("CTH 562_XML_HDivT/KBo 48.25.xml",
             "CTH 570_XML_HDivT/KUB 50.123.xml")
    manifest = repair.read_manifest(PATCHES)
    ledger = convert.Ledger()
    out = tmp_path/"tf"
    assert convert.build(CORPUS,out,files=[CORPUS/n for n in names],
                         patches=manifest,ledger=ledger,load=False)
    assert ledger.converted == 2
    assert ledger.marker_src == ledger.marker_fed == ledger.marker_out
    assert structure.graph_counts(out)["lineexpl"] == 7
    from tf.fabric import Fabric
    api = Fabric(locations=str(out),silent="deep").load("otype oslots src_file line_explanation order",silent="deep")
    assert api
    for doc in api.F.otype.s("document"):
        rel = api.F.src_file.v(doc)
        raw = (CORPUS/rel).read_bytes()
        if rel in manifest:
            sha, patches = manifest[rel]
            raw = repair.apply(raw,patches,expect_sha=sha)
        expected = ["".join(el.itertext()) for el in etree.fromstring(raw).xpath("//*[local-name()='LineNrExpl']")]
        nodes = sorted(api.L.d(doc,otype="lineexpl"),key=api.F.order.v)
        assert [api.F.line_explanation.v(n) or "" for n in nodes] == expected


def test_line_explanations_get_their_own_empty_slot_in_source_order(tmp_path):
    """ADR-0001 rule 8: an `AO:LineNrExpl` has its own source position, so it gets a
    synthetic empty slot *there*. Borrowing the preceding real sign put explanations
    inside the wrong line (`line` contains `lineexpl`, `L.u`) and made `T.text` show
    a sign that is not part of the explanation."""
    root = tmp_path / "corpus" / "CTH 999_XML_TLH"
    root.mkdir(parents=True)
    raw = b'''<AOxml xmlns:AO="http://hethiter.net/ns/AO/1.0">
<AOHeader><docID>slots</docID></AOHeader>
<body><div1><text xml:lang="Hit"><AO:Manuscripts><AO:TxtPubl>slots</AO:TxtPubl></AO:Manuscripts>
<lb lnr="Vs. 1" cu="&#x12000;"/><w>a</w>
<lb lnr="Vs. 2" cu="&#x12001;&#x12002;"/><AO:LineNrExpl>Vs. 4</AO:LineNrExpl><w>b</w><AO:LineNrExpl>m</AO:LineNrExpl><w>c</w>
</text></div1></body></AOxml>'''
    (root / "slots.xml").write_bytes(raw)
    api = convert.build(root.parent, tmp_path / "tf")
    assert api
    F, L, T = api.F, api.L, api.T
    anchor = getattr(F, "anchor", None)

    def is_anchor(slot):
        return bool(anchor and anchor.v(slot))

    real = {F.sym.v(s): s for s in F.otype.s("sign") if not is_anchor(s)}
    assert sorted(real) == ["a", "b", "c"], "explanations must not become readings"
    lines = {F.lnr.v(n): n for n in F.otype.s("line")}
    nodes = sorted(F.otype.s("lineexpl"), key=F.order.v)
    assert [F.line_explanation.v(n) for n in nodes] == ["Vs. 4", "m"]

    own = []
    for node in nodes:
        slots = L.d(node, otype="sign")
        assert len(slots) == 1, "one positional anchor per explanation"
        (slot,) = slots
        assert slot not in real.values(), "borrowed a neighbouring real sign"
        assert is_anchor(slot) and F.type.v(slot) == "empty"
        assert not F.sym.v(slot), "an empty anchor must not carry visible content"
        assert T.text(node) == "", "an explanation must not render a sign"
        own.append(slot)

    first, second = own
    # Source order: Vs. 1 a | Vs. 2 <expl Vs. 4> b <expl m> c
    assert real["a"] < first < real["b"] < second < real["c"]
    # Both explanations sit in line Vs. 2, where the source puts them -- the first
    # one previously landed in Vs. 1 by borrowing `a`.
    for node in nodes:
        assert L.u(node, otype="line") == (lines["Vs. 2"],)
