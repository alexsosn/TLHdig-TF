# Installing and loading TLHdig-TF

This is the single canonical installation page. Everything else in this repository links
here rather than repeating install commands, so there is only one place to keep correct.

TLHdig-TF is pre-alpha. `main` carries one supported current generated artifact,
`tf/0.5.0`. Its bytes and schema may change as correctness work lands, and historical
generated snapshots are not a compatibility promise. Read
[`../KNOWN-ISSUES.md`](../KNOWN-ISSUES.md) before drawing conclusions from the data.

## Which path do you want?

| You want | Use | Needs network at load time |
|---|---|---|
| The corpus in Python, reproducibly pinned | **A — local clone** | no |
| Text-Fabric to fetch and cache it for you | **B — Text-Fabric acquisition** | first time only |
| The corpus through the Agora / Context-Fabric MCP | **C — Agora** | handled by Agora |

All three resolve to the same current artifact. Path A is the most deterministic and is
what the documentation's query examples assume.

## A — local clone (recommended)

```bash
git clone https://github.com/alexsosn/TLHdig-TF.git
cd TLHdig-TF
python -m pip install text-fabric==13.1.0
```

The dataset is committed, so the clone already contains it. Load only the features you
need — `loadAll()` is convenient but expensive:

```python
from tf.fabric import Fabric

TF = Fabric(locations="tf/0.5.0")
api = TF.load("sym after trans lemma gloss morph pos cu_sign cu_aligned")
F, L, S, T = api.F, api.L, api.S, api.T
```

The clone includes the current TF artifact and the pinned source corpus; Git history may increase transfer size.

## B — Text-Fabric acquisition

Text-Fabric can fetch the app and dataset into `~/text-fabric-data` itself:

```bash
python -m pip install 'text-fabric[github]==13.1.0' 'PyGithub<2.7'
```

```python
from tf.app import use

A = use("alexsosn/TLHdig-TF", hoist=globals())
```

or the browser:

```bash
tf alexsosn/TLHdig-TF
```

Two parts of that install line are load-bearing, and the plain
`pip install text-fabric==13.1.0` from path A will not work here:

- **`[github]`** installs Text-Fabric's GitHub backend. Without it, acquisition fails with
  `Backend provider github not supported`.
- **`PyGithub<2.7`** is required because Text-Fabric 13.1.0 calls
  `get_rate_limit().core`. PyGithub 2.7.0 changed that return type to
  `RateLimitOverview`, so newer PyGithub aborts the download with
  `'RateLimitOverview' object has no attribute 'core'`. The pin is a consumer-side
  workaround for an upstream incompatibility, not a project requirement; it is
  deliberately absent from `requirements.txt`, which pins the *build* environment and is
  bound by `BUILD-MANIFEST.json`.

No checkout specifier is needed. Text-Fabric resolves the latest GitHub release if one is
published, and otherwise the default-branch head; either way
`programs/check_distribution.py` holds that target to the current artifact. See
[research-distribution-acquisition.md](research-distribution-acquisition.md) for the
resolution rules.

A [fresh-user online E2E run on 18 November
2026](https://github.com/alexsosn/TLHdig-TF/actions/runs/44378687539)
verified the earlier TF 0.4.0 release without any pre-existing clone or cache:
the downloaded files matched `BUILD-MANIFEST.json`, the original-source
KBo 31.40 and KBo 41.49+ readings were present, and a real `tf` CLI
browser served passage/search requests. On that Ubuntu runner, acquisition
plus the full app load took about **231 seconds and 11.8 GiB peak RSS**.
The CLI from the newly acquired cache reached a live HTTP response in about
**28 seconds**, peaking at **12.3 GiB**. These are measurements, not
hardware-minimum guarantees. Prefer the selective local `Fabric` route on
lower-memory machines, and see [browser guidance](browser.md).

**Speed depends on whether a release asset is published.** Text-Fabric fetches a release
asset named `tf-0.5.0.zip` as a single download. The earlier 0.4.0 ZIP was ~127 MB. Without one it walks the GitHub
contents API file by file, which for this ~400 MB dataset is slow enough to be impractical
— a measured attempt reached 30 of 140 files in about ten minutes. If the current release
is not carrying its asset, use path A instead. Maintainers: publish the asset with
`python programs/publish_release.py --publish` (see [RELEASE.md](RELEASE.md)).

The dataset lands in `~/text-fabric-data/github/alexsosn/TLHdig-TF/tf/0.5.0/`. When it
arrives via the release asset it includes `BUILD-MANIFEST.json`, so you can check the
bytes you received against it:

```bash
python programs/verify_dataset.py ~/text-fabric-data/github/alexsosn/TLHdig-TF/tf/0.5.0
```

That compares every main-module file to the manifest's per-file hashes. It is narrower
than `check_build_manifest.py`, which verifies a full repository checkout including inputs,
converter identity and the optional provenance module — none of which a downloaded dataset
carries.

Because pre-alpha releases are replaced **under the same tag**, Text-Fabric 13.1
may reuse cached app code even when that tag now points to a newer commit.
For an **app-only UI update**, refresh just the app from the latest `main`
while leaving the already downloaded release corpus cached:

```python
from tf.app import use
A = use("alexsosn/TLHdig-TF:hot")
```

This `:hot` selector applies to the **app**; omitting the `checkout` argument
keeps corpus acquisition on the normal release path. You can likewise run
`tf alexsosn/TLHdig-TF:hot -noweb` for the local browser. Start a new
Python/CLI process after an update. This app-only shortcut is appropriate
when the corpus itself is unchanged.

When a pre-alpha rebuild also changes the **TF data**, a cached data copy can
fall behind. To force the current default-branch head for both app **and
data**, instead of the cached release:

```python
A = use("alexsosn/TLHdig-TF:hot", checkout="hot", hoist=globals())
```

Note that `checkout="hot"` fetches the **entire dataset** file-by-file
and is therefore slow for this corpus. Use it only when you specifically
need data newer than the release; for UI-only updates, prefer the app-only
`:hot` selector above.

## C — Agora / Context-Fabric

The corpus is registered in the Agora resource registry as `TLHdig-TF`:

```python
load_corpus("TLHdig-TF")
```

Agora requires its registry entry to be updated to `tf/0.5.0` for this release. It does a sparse git checkout of the registry's `tf_path` from the upstream default
branch. It does not use GitHub releases and does not need `app/`, so it follows the artifact at that configured path. See [AGORA-INTEGRATION.md](AGORA-INTEGRATION.md) for the registry
entry and the loader contract.

## Verifying what you got

The dataset carries its own build record:

```bash
python programs/check_build_manifest.py
```

That recomputes input, executable/config and generated-output identities against
`tf/0.5.0/BUILD-MANIFEST.json`. See [RELEASE.md](RELEASE.md) for what the manifest
asserts and what it deliberately does not.

Within a Python session, the loaded version is on the dataset itself:

```python
print(TF.features["otype"].metaData.get("version"))
```

## Licensing

The converter code is MIT. The corpus under `corpus/` and the generated dataset under
`tf/` are CC-BY-4.0, inherited from the source dataset, which must be attributed. Every
`.tf` file carries `@license` and `@attribution`, so the dataset answers this on its own
once detached from the repository. Cite the source dataset, not this conversion, for any
Hittitological claim — see [`../CITATION.cff`](../CITATION.cff).
