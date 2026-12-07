#!/usr/bin/env python3
"""Publish the current validated artifact as a downloadable GitHub release (#47).

Why a release at all, when pre-alpha policy (#115) keeps one mutable current artifact on
``main``? Because of how Text-Fabric acquires data. ``downloadRelease()`` looks for an
asset named ``tf-<version>.zip`` and fetches that single file; without it, TF falls back
to walking the GitHub contents API file by file, which for this 400 MB dataset is slow
enough to be unusable in practice.

So the release exists purely as a **download accelerator** for the current artifact. It is
not a compatibility promise and carries no certification: see ``docs/RELEASE.md``.

The invariant ``programs/check_distribution.py`` enforces is that a published release must
be *current*. Rebuilding the artifact therefore means re-running this script (one command)
or demoting the release to a prerelease. The gate tells you which is outstanding.

Usage::

    python programs/publish_release.py            # show what would happen
    python programs/publish_release.py --publish   # actually create/replace the release

Requires the ``gh`` CLI, authenticated.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from zipfile import ZIP_DEFLATED, ZipFile

sys.path.insert(0, str(Path(__file__).resolve().parent))

import distribution  # noqa: E402
from tlhdig import SOURCE_VERSION, TF_VERSION  # noqa: E402
from tlhdig.paths import ROOT  # noqa: E402

#: Must match Text-Fabric's expected asset name: `relative` ("/tf") flattened, plus
#: the version. See tf/advanced/repo.py::downloadRelease.
ASSET = f"tf-{TF_VERSION}.zip"
TAG = f"tlhdig-{SOURCE_VERSION}_tf-{TF_VERSION}"


def _run(args: list[str], **kwargs) -> str:
    return subprocess.run(
        args, check=True, capture_output=True, text=True, **kwargs
    ).stdout.strip()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--publish",
        action="store_true",
        help="create or replace the release; without it, only report the plan",
    )
    parser.add_argument("--tag", default=TAG)
    parser.add_argument(
        "--target",
        default=None,
        help=(
            "commit the release tag points at; defaults to HEAD. Must be on the remote "
            "default branch either way, since bare acquisition reads app/config.yaml "
            "from this commit."
        ),
    )
    parser.add_argument(
        "--notes",
        default=None,
        help="release notes; defaults to a generated pre-alpha notice",
    )
    return parser


def build_asset(dest: Path) -> tuple[Path, int, int]:
    """Zip the current artifact flat, the way Text-Fabric extracts it.

    TF extracts the asset with ``extractall()`` straight into
    ``~/text-fabric-data/.../tf/<version>/``, so members must sit at the zip root with no
    directory prefix. Unlike TF's own ``zipData``, this includes
    ``BUILD-MANIFEST.json``, so the bytes can be checked against their own build record
    with ``programs/verify_dataset.py``.
    """
    source = ROOT / "tf" / TF_VERSION
    if not source.is_dir():
        raise SystemExit(f"no current artifact at {source}")

    files = sorted(
        path
        for path in source.iterdir()
        if path.is_file() and not path.is_symlink()
    )
    if not files:
        raise SystemExit(f"{source} contains no regular files")

    target = dest / ASSET
    with ZipFile(target, "w", compression=ZIP_DEFLATED, compresslevel=6) as zf:
        for path in files:
            zf.write(path, arcname=path.name)

    raw = sum(path.stat().st_size for path in files)
    return target, len(files), raw


def validate_release_asset_digest(release: dict, name: str, expected: str) -> None:
    """Ensure the public GitHub-hosted ZIP matches the bytes just uploaded.

    A tagged Git-tree manifest does not establish uploaded release-asset content.
    GitHub's asset SHA256 is independent server-side evidence, and must match
    the locally hashed ZIP. Unknown or absent digests fail closed.
    """
    assets = [a for a in release.get("assets", [])
              if isinstance(a, dict) and a.get("name") == name]
    if len(assets) != 1 or assets[0].get("digest") != expected:
        raise ValueError(
            f"published asset {name} digest mismatch/missing/duplicate: "
            f"expected {expected}, found {[a.get('digest') for a in assets]}"
        )


def release_notes(tag: str) -> str:
    """Default release notes.

    These are the first thing a downloader reads, so they must not misattribute
    verification. ``check_build_manifest.py`` verifies a *repository checkout*; the
    asset deliberately carries neither the inputs nor the provenance module it needs.
    What a downloaded copy can be checked against is its own shipped per-file hashes,
    which is ``verify_dataset.py``'s narrower job. Guarded by
    ``test_install_contract.py``.
    """
    blob = f"https://github.com/{distribution.ORG}/{distribution.REPO}/blob/{tag}"
    cached = (
        f"~/text-fabric-data/github/{distribution.ORG}/{distribution.REPO}"
        f"/tf/{TF_VERSION}"
    )
    return (
        f"Pre-alpha download snapshot of the current Text-Fabric artifact "
        f"`tf/{TF_VERSION}` for upstream TLHdig {SOURCE_VERSION}.\n\n"
        f"This release exists so Text-Fabric can fetch the dataset as a single "
        f"`{ASSET}` asset instead of walking the GitHub contents API. It is **not** "
        f"a compatibility promise and carries no certification; `main` holds one "
        f"mutable current artifact during pre-alpha.\n\n"
        f"Install and load instructions: [docs/install.md]({blob}/docs/install.md).\n"
        f"Known limitations: [KNOWN-ISSUES.md]({blob}/KNOWN-ISSUES.md).\n\n"
        f"The asset unpacks flat into `tf/{TF_VERSION}/` and includes "
        f"`BUILD-MANIFEST.json`, so a downloaded copy can be checked against its "
        f"own build record with "
        f"[programs/verify_dataset.py]({blob}/programs/verify_dataset.py) "
        f"from a checkout of this repository:\n\n"
        f"```bash\npython programs/verify_dataset.py {cached}\n```\n\n"
        f"That compares every main-module file with the manifest's per-file hashes. "
        f"`check_build_manifest.py` is a wider, different check: it verifies a "
        f"repository checkout -- inputs, converter identity and the provenance "
        f"module -- none of which this asset carries."
    )


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)

    # Never publish bytes the manifest does not vouch for.
    subprocess.run(
        [sys.executable, str(ROOT / "programs" / "check_build_manifest.py")], check=True
    )

    manifest = json.loads(
        (ROOT / "tf" / TF_VERSION / "BUILD-MANIFEST.json").read_text(encoding="utf8")
    )
    code_commit = manifest["codeCommit"]
    head = _run(["git", "-C", str(ROOT), "rev-parse", args.target or "HEAD"])

    # A release must point at a commit the remote actually has, and at one that is on
    # the default branch: bare Text-Fabric acquisition takes app/config.yaml from the
    # release's own commit, so a release targeting an unpushed or side-branch commit
    # would hand clean users an app that does not exist upstream.
    probe = subprocess.run(
        ["gh", "repo", "view", "--json", "defaultBranchRef", "-q", ".defaultBranchRef.name"],
        capture_output=True,
        text=True,
    )
    default = probe.stdout.strip() if probe.returncode == 0 and probe.stdout.strip() else "main"
    _run(["git", "-C", str(ROOT), "fetch", "--quiet", "origin", default])
    on_default = subprocess.run(
        [
            "git",
            "-C",
            str(ROOT),
            "merge-base",
            "--is-ancestor",
            head,
            f"origin/{default}",
        ]
    ).returncode == 0
    if not on_default:
        raise SystemExit(
            f"refusing: {head[:12]} is not an ancestor of origin/{default}. "
            f"Push and merge first, or pass --target with a commit already on "
            f"origin/{default}."
        )

    # The artifact bytes being zipped must be the ones that commit actually carries,
    # otherwise the published asset would not match the release it claims to be.
    committed = _run(
        ["git", "-C", str(ROOT), "rev-parse", f"{head}:tf/{TF_VERSION}"]
    )
    local_tree = _run(
        ["git", "-C", str(ROOT), "rev-parse", f"HEAD:tf/{TF_VERSION}"]
    )
    if committed != local_tree:
        raise SystemExit(
            f"refusing: tf/{TF_VERSION} at {head[:12]} ({committed[:12]}) differs from "
            f"the tree being zipped ({local_tree[:12]})"
        )

    tmp = Path(tempfile.mkdtemp(prefix="tlhdig-release-"))
    try:
        asset, count, raw = build_asset(tmp)
        packed = asset.stat().st_size

        print(f"tag            {args.tag}")
        print(f"asset          {ASSET}")
        print(f"files          {count}")
        print(f"raw            {raw / 1e6:.1f} MB")
        print(f"compressed     {packed / 1e6:.1f} MB")
        print(f"HEAD           {head}")
        print(f"manifest code  {code_commit}")

        notes = args.notes or release_notes(args.tag)

        print("\n--- release notes ---")
        print(notes)
        print("--- end notes ---")

        if not args.publish:
            print("\ndry run; pass --publish to create or replace the release")
            return 0

        existing = subprocess.run(
            ["gh", "release", "view", args.tag, "--json", "tagName"],
            capture_output=True,
            text=True,
        )
        if existing.returncode == 0:
            print(f"\nreplacing existing release {args.tag}")
            _run(["gh", "release", "delete", args.tag, "--yes", "--cleanup-tag"])

        _run(
            [
                "gh",
                "release",
                "create",
                args.tag,
                str(asset),
                "--title",
                args.tag,
                "--notes",
                notes,
                "--latest",
                "--target",
                head,
            ]
        )
        print(f"published {args.tag} with {ASSET}")

        # Independently verify the actual GitHub-hosted archive against the
        # just-built local bytes before claiming that acquisition is safe.
        import hashlib
        with asset.open("rb") as stream:
            expected_digest = "sha256:" + hashlib.file_digest(stream, "sha256").hexdigest()
        release = json.loads(_run([
            "gh", "api",
            f"repos/{distribution.ORG}/{distribution.REPO}/releases/tags/{args.tag}",
        ]))
        try:
            validate_release_asset_digest(release, ASSET, expected_digest)
        except ValueError as exc:
            raise SystemExit(f"published ZIP integrity verification failed: {exc}") from exc
        print(f"verified hosted archive digest: {expected_digest}")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

    print("\nverifying clean-user resolution")
    return subprocess.run(
        [sys.executable, str(ROOT / "programs" / "check_distribution.py"), "--mode", "release"]
    ).returncode


if __name__ == "__main__":
    raise SystemExit(main())
