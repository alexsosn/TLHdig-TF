"""Real Text-Fabric 13.1 browser/HTTP product smoke (#45).

The test is opt-in because building a fresh browser kernel loads the large
current corpus. It never contacts live TLHdig and imports Text-Fabric only in
a child whose HOME is isolated *before* process start.
"""
from __future__ import annotations

import json
import os
import shutil
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
PREFIX = "TLHDIG_BROWSER_SMOKE_JSON="

sys.path.insert(0, str(ROOT / "programs"))
from tlhdig import TF_VERSION  # noqa: E402

# Compare raw TF hits, not the browser's potentially condensed HTTP results.
RESEARCH_QUERY = r'''
def research_result(api):
    from time import perf_counter
    import resource

    start = perf_counter()
    nodes = sorted(row[0] for row in api.S.search("analysis lemma=wed=a-"))
    query_seconds = round(perf_counter() - start, 3)
    expected = sorted(
        n for n in api.F.lemma.s("wed=a-") if api.F.otype.v(n) == "analysis"
    )
    assert nodes and nodes == expected, "raw search differs from feature index"
    line = api.T.nodeFromSection(("KUB 21.8", "Vs. II", "1′"))
    assert line is not None, "missing documented passage"
    passage = api.T.text(line, fmt="text-orig-plain")
    assert passage.strip(), "empty documented passage"
    return {
        "analysis_nodes": nodes,
        "passage_text": passage,
        "query_seconds": query_seconds,
        "research_max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    }
'''

SELECTIVE_CHILD = RESEARCH_QUERY + r'''
import json
import os
from pathlib import Path
from time import perf_counter

from tf.core import files
assert Path(files._homeDir).resolve() == Path(os.environ["HOME"]).resolve()
from tf.fabric import Fabric

start = perf_counter()
TF = Fabric(locations=os.environ["TLHDIG_SELECTIVE_DATA"])
api = TF.load("sym after trans lemma morph gloss docid lnno")
assert api, "selective Fabric load failed"
load_seconds = round(perf_counter() - start, 2)
assert TF.features["otype"].metaData.get("version") == os.environ["TLHDIG_EXPECTED_TF_VERSION"]
result = research_result(api)
result["load_seconds"] = load_seconds
print("TLHDIG_BROWSER_SMOKE_JSON=" + json.dumps(result, sort_keys=True), flush=True)
'''

CHILD = RESEARCH_QUERY + r'''
import json
import os
from pathlib import Path
import resource
from time import perf_counter

home = Path(os.environ["HOME"]).resolve()
# HOME isolation must be verified before any first TF import.
from tf.core import files
assert Path(files._homeDir).resolve() == home, (
    "Text-Fabric cached another home", files._homeDir, str(home)
)

from tf.browser.web import setup
start = perf_counter()
webapp = setup(False, "alexsosn/TLHdig-TF:clone", "--checkout=clone")
assert webapp is not None, "real TF browser setup failed"
load_seconds = round(perf_counter() - start, 2)
# Inspect the actual pinned TF browser kernel rather than trusting a URL label.
# The stock route captures Web in a closure (pinned TF 13.1 factory(web)).
query_view = webapp.view_functions["serveQueryBare"]
route_cells = dict(zip(
    query_view.__code__.co_freevars,
    (cell.cell_contents for cell in query_view.__closure__),
))
web = route_cells["web"]
context = web.context
assert context.version == "0.4.0", ("wrong current TF version", context.version)
expected_app = home / "github" / "alexsosn" / "TLHdig-TF" / "app"
assert Path(context.appPath).resolve() == expected_app.resolve(), (
    "app did not come from isolated clone", context.appPath, str(expected_app)
)
provenance = web.kernelApi.app.isLoaded("srcxml src_span", pretty=False)
assert not any(provenance.values()), ("optional provenance loaded", provenance)
condense_type = context.condenseType
assert condense_type in web.kernelApi.app.api.N.otypeRank, (
    "invalid browser selection", condense_type
)
# #76: real source-attested, multi-candidate line rendered by the actual
# browser app. This line is the same one used by the current-corpus HTML
# research run 44381678054, but resolve by scholarly section, not node ID.
app = web.kernelApi.app
research = research_result(app.api)
interlinear_line = app.api.T.nodeFromSection(("KUB 21.8", "Vs. II", "2′"))
assert interlinear_line is not None, "research fixture line could not be navigated"
pretty = app.pretty(interlinear_line, _asString=True)
assert "tlh-word-analyses" in pretty, "native word-owned candidate hook missing"
# Source-pinned DOM assertion: every candidate group must have exactly one
# word container ancestor, rather than wrapping as a line-level flex sibling.
from lxml import html as lxml_html
# Pinned TF 13.1 render._getNodePart() emits <a href="#" class="nd">
# inside the live browser, but <span class="nd"> in notebook/research
# pretty() mode. Select a direct label child without hardcoding its tag.
WORD_OWNER_XPATH = (
    'ancestor::div[contains(concat(" ", normalize-space(@class), " "), " contnr ")]'
    '[./div[contains(concat(" ", normalize-space(@class), " "), " lbl ")]'
    '/*[contains(concat(" ", normalize-space(@class), " "), " nd ")]'
    '[normalize-space()="word"]]'
)
tree = lxml_html.fromstring(pretty)
groups = tree.xpath(
    '//*[contains(concat(" ", normalize-space(@class), " "), " tlh-word-analyses ")]'
)
assert groups, "no word-owned candidate group in source-known pretty line"
for group in groups:
    word_ancestors = group.xpath(
        WORD_OWNER_XPATH
    )
    assert len(word_ancestors) == 1, (
        "candidate rows escaped their owning TF word container",
        group.get("class"),
    )
assert "Candidate 1" in pretty and "Candidate 2" in pretty, (
    "source morphological alternatives were lost"
)
assert "tlh-sign" in pretty, "sign-local Hittitological renderer regressed"
assert not tree.xpath(
    '//*[contains(concat(" ", normalize-space(@class), " "), " nd ")]'
    '[normalize-space()="analysis"]'
), "equal-slot analysis nodes were unsafely unhidden into the TF tree"
# Independently reconcile rendered candidate rows to the released source
# graph. Merely finding one visible candidate would miss dropped alternatives.
for line_label, expected_count in (("2′", 7), ("3′", 10)):
    line_node = app.api.T.nodeFromSection(("KUB 21.8", "Vs. II", line_label))
    assert line_node is not None, ("missing real interlinear line", line_label)
    graph_candidates = sum(
        len(app.api.E.analyses.f(word))
        for word in app.api.L.d(line_node, otype="word")
    )
    assert graph_candidates == expected_count, (
        "research fixture changed or source graph lost alternatives",
        line_label, graph_candidates
    )
    line_html = app.pretty(line_node, _asString=True)
    line_dom = lxml_html.fromstring(line_html)
    rendered_candidates = line_dom.xpath(
        '//*[contains(concat(" ", normalize-space(@class), " "), " tlh-analysis-candidate ")]'
    )
    assert len(rendered_candidates) == graph_candidates, (
        "real TF pretty silently omitted or duplicated source candidates",
        line_label, len(rendered_candidates), graph_candidates
    )
    for candidate in rendered_candidates:
        owners = candidate.xpath(
            WORD_OWNER_XPATH
        )
        assert len(owners) == 1, "a candidate is not owned by exactly one word"
client = webapp.test_client()

root = client.get("/")
assert root.status_code == 200, ("GET /", root.status_code, root.data[-500:])
assert b"TLHdig" in root.data, "homepage missing TLHdig corpus identity"

passage = client.post("/passage", data={
    "sec0": "KUB 21.8",
    "sec1": "Vs. II",
    "sec2": "1\u2032",
    "textFormat": "text-orig-plain",
})
assert passage.status_code == 200, (
    "POST /passage", passage.status_code, passage.data[-500:]
)
passage_data = passage.get_json()
assert isinstance(passage_data, dict)
assert passage_data.get("table"), ("empty passage", passage_data)

query = client.post("/query", data={
    "query": "analysis lemma=wed=a-",
    "condenseType": condense_type,
    "batch": "10",
    "position": "1",
    "textFormat": "text-orig-plain",
})
assert query.status_code == 200, (
    "POST /query", query.status_code, query.data[-500:]
)
query_data = query.get_json()
assert isinstance(query_data, dict) and query_data.get("status") is True, (
    "query error", query_data
)
assert query_data.get("nResults", 0) > 0, (
    "no attested morphology results", query_data
)
assert query_data.get("table"), "query returned no rendered table"

css = client.get("/data/static/display.css")
assert css.status_code == 200, ("app CSS", css.status_code)
assert b"tlh-sign" in css.data, "corpus-specific sign renderer CSS missing"

print("TLHDIG_BROWSER_SMOKE_JSON=" + json.dumps({
    "mode": "isolated-clone",
    "research": research,
    "home": str(home),
    "app_path": str(Path(context.appPath).resolve()),
    "tf_version": context.version,
    "condense_type": condense_type,
    "provenance_loaded": False,
    "interlinear_word_candidates": pretty.count('class="tlh-analysis-candidate'),
    "load_seconds": load_seconds,
    "max_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    "root_status": root.status_code,
    "passage_status": passage.status_code,
    "query_status": query.status_code,
    "query_nresults": query_data["nResults"],
    "css_status": css.status_code,
}, sort_keys=True), flush=True)
'''


@pytest.mark.skipif(
    os.environ.get("TLHDIG_BROWSER_SMOKE") != "1",
    reason="real current-artifact browser integration is a dedicated opt-in gate",
)
def test_browser_root_passage_query_and_css_from_clean_home(tmp_path):
    home = tmp_path / "clean-home"
    home.mkdir()
    clone = home / "github" / "alexsosn" / "TLHdig-TF"
    clone.parent.mkdir(parents=True)
    clone.symlink_to(ROOT, target_is_directory=True)
    assert not (home / "text-fabric-data").exists()

    env = os.environ.copy()
    env["HOME"] = str(home)
    env["XDG_CACHE_HOME"] = str(home / ".cache")
    env.pop("PYTHONPATH", None)
    process = subprocess.run(
        [sys.executable, "-c", CHILD],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=1200,
        check=False,
    )
    assert process.returncode == 0, (
        f"isolated browser process failed {process.returncode}\n"
        f"STDOUT:\n{process.stdout[-7000:]}\n"
        f"STDERR:\n{process.stderr[-7000:]}"
    )
    markers = [
        line.removeprefix(PREFIX)
        for line in process.stdout.splitlines()
        if line.startswith(PREFIX)
    ]
    assert len(markers) == 1, process.stdout[-5000:]
    result = json.loads(markers[0])
    assert result["home"] == str(home.resolve())
    assert result["tf_version"] == "0.4.0"
    assert result["provenance_loaded"] is False
    assert result["app_path"] == str((clone / "app").resolve())
    assert all(result[key] == 200 for key in (
        "root_status", "passage_status", "query_status", "css_status"
    ))
    assert result["query_nresults"] > 0
    # The full browser has exited before the selective child starts. Copy only
    # flat feature files, never TF's generated binary cache or provenance.
    selective_data = tmp_path / "selective-data"
    selective_data.mkdir()
    copy_feature_files(ROOT / "tf" / TF_VERSION, selective_data)
    assert (selective_data / "otype.tf").is_file()
    selective_home = tmp_path / "selective-home"
    selective_home.mkdir()
    selective_env = {
        **env,
        "HOME": str(selective_home),
        "XDG_CACHE_HOME": str(selective_home / ".cache"),
        "TLHDIG_SELECTIVE_DATA": str(selective_data),
        "TLHDIG_EXPECTED_TF_VERSION": TF_VERSION,
    }
    selective_process = subprocess.run(
        [sys.executable, "-c", SELECTIVE_CHILD],
        cwd=tmp_path,
        env=selective_env,
        capture_output=True,
        text=True,
        timeout=1200,
        check=False,
    )
    assert selective_process.returncode == 0, (
        f"selective Fabric failed {selective_process.returncode}\n"
        f"STDOUT:\n{selective_process.stdout[-7000:]}\n"
        f"STDERR:\n{selective_process.stderr[-7000:]}"
    )
    selective_markers = [
        line.removeprefix(PREFIX)
        for line in selective_process.stdout.splitlines()
        if line.startswith(PREFIX)
    ]
    assert len(selective_markers) == 1, selective_process.stdout[-5000:]
    selective = json.loads(selective_markers[0])
    assert_same_research_result(result["research"], selective)
    # Do not dump the entire hit list or duplicate the passage into CI logs.
    for measurement in (result["research"], selective):
        measurement["analysis_count"] = len(measurement.pop("analysis_nodes"))
        measurement.pop("passage_text")
    result["selective_fabric"] = selective
    result["selective_cache"] = "fresh feature-only copy; OS page cache uncontrolled"
    print(json.dumps(result, indent=2))


def copy_feature_files(source, dest):
    """Copy only flat feature files: never TF's `.tf/` binary cache or a symlink."""
    for feature in source.glob("*.tf"):
        if feature.name.startswith(".") or feature.is_symlink() or not feature.is_file():
            continue
        shutil.copy2(feature, dest / feature.name)
    return sorted(path.name for path in dest.iterdir())


def test_feature_copy_skips_the_binary_cache_a_prior_load_leaves(tmp_path):
    """The full browser runs first and leaves TF's `.tf/` cache directory inside the
    artifact; `*.tf` matches that directory too (CI run 45516726087)."""
    source = tmp_path / "artifact"
    (source / ".tf").mkdir(parents=True)
    (source / ".tf" / "otype.tfx").write_bytes(b"cache")
    (source / "otype.tf").write_text("@node\n", encoding="utf8")
    (source / "lemma.tf").write_text("@node\n", encoding="utf8")
    dest = tmp_path / "copy"
    dest.mkdir()

    assert copy_feature_files(source, dest) == ["lemma.tf", "otype.tf"]


def assert_same_research_result(full, selective):
    assert full["analysis_nodes"] and (
        full["analysis_nodes"] == selective["analysis_nodes"]
    ), "analysis nodes differ or are empty"
    assert full["passage_text"].strip() and (
        full["passage_text"] == selective["passage_text"]
    ), "passage differs or is empty"


def test_selective_research_comparison_rejects_equal_count_different_nodes():
    """Equal cardinality alone cannot establish identical research results."""
    full = {"analysis_nodes": [11, 19], "passage_text": "nu"}
    selective = {"analysis_nodes": [11, 23], "passage_text": "nu"}
    with pytest.raises(AssertionError, match="analysis nodes"):
        assert_same_research_result(full, selective)


def test_selective_research_comparison_rejects_passage_drift_and_empty_results():
    full = {"analysis_nodes": [11, 19], "passage_text": "nu"}
    assert_same_research_result(full, dict(full))
    with pytest.raises(AssertionError, match="passage"):
        assert_same_research_result(full, {**full, "passage_text": "ma"})
    empty = {"analysis_nodes": [], "passage_text": "nu"}
    with pytest.raises(AssertionError, match="analysis nodes"):
        assert_same_research_result(empty, empty)
