"""RUNTIME-MANIFEST.json for the Mac runtime (WORKER mac-build-1204): what is in the tarball, from where, and its hash. Standard library only; printed to stdout.

    python3 -I tools/mac_runtime_manifest.py <tarball> <site-packages folder>"""
import hashlib
import importlib.metadata as md
import json
import os
import platform
import sys

tgz, site = sys.argv[1], sys.argv[2]
h = hashlib.sha256()
with open(tgz, "rb") as f:
    for chunk in iter(lambda: f.read(1 << 20), b""):
        h.update(chunk)
libs = {d.metadata["Name"]: d.version for d in md.distributions(path=[site])}
print(json.dumps({
    "schema": "ryagram.mac-runtime/0", "arch": os.environ.get("ARCH"), "macos_floor": os.environ.get("MACOS_FLOOR"), "macos_runner": platform.mac_ver()[0],
    "python": sys.version.split()[0], "python_build": os.environ.get("PBS_NAME"), "python_build_sha256": os.environ.get("PBS_SHA"),
    "libraries": dict(sorted(libs.items())), "tarball": os.path.basename(tgz), "tarball_sha256": h.hexdigest(), "commit": os.environ.get("GITHUB_SHA"),
    "contains": "third-party only: Python and the pinned libraries. No Ryagram code, no ffmpeg.", "signed": False}, indent=1))
