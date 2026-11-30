# tools/scripts/check_versions.py — Allineamento versioni bloccante (ACTD)
# Confronta la versione dichiarata in (fonte unica: packaging/version.json):
#   packaging/version.json (array "version": [x, y, z])
#   actd_build/actd_mods/actd_header.py (bl_info "version": (x, y, z))
#   actd_build/auto_copy_transforms_def/__init__.py (commento "versione X.Y.Z")
#   packaging/blender_manifest.toml (version = "x.y.z")
#   README.md (badge shields.io version-X.Y.Z)
#   CHANGELOG.md (primo titolo sezione "## [x.y.z]", ignora [Unreleased])
#
# Se una versione differisce, la build deve fallire con errore esplicito.
# Uso:
#   python tools/scripts/check_versions.py [--root <path>]
# Exit: 0 se tutte le versioni allineate, 1 altrimenti.
# Output: "VERSION_CHECK_OK | version=x.y.z" o "VERSION_MISMATCH | ..."

import argparse
import json
import os
import re
import sys


def _read(path):
    """Legge il file in utf-8, restituisce None se assente/illeggibile."""
    try:
        with open(path, "r", encoding="utf-8", errors="ignore") as fh:
            return fh.read()
    except OSError:
        return None


def extract_version(path, pattern):
    """Estrae la versione con regex dal file, oppure None."""
    text = _read(path)
    if text is None:
        return None
    m = re.search(pattern, text)
    return m.group(1) if m else None


def version_from_json(path):
    """Versione da packaging/version.json: array "version": [x, y, z]."""
    text = _read(path)
    if text is None:
        return None
    try:
        data = json.loads(text)
    except ValueError:
        return None
    arr = data.get("version")
    if isinstance(arr, (list, tuple)) and len(arr) == 3:
        return ".".join(str(int(n)) for n in arr)
    return None


def version_first_changelog(path):
    """Primo ## [x.y.z] del CHANGELOG, ignorando ## [Unreleased]."""
    text = _read(path)
    if text is None:
        return None
    for line in text.splitlines():
        if line.startswith("## ["):
            m = re.search(r"## \[(\d+\.\d+\.\d+)\]", line)
            if m:
                return m.group(1)
    return None


def main():
    parser = argparse.ArgumentParser(description="Verifica allineamento versioni (ACTD).")
    parser.add_argument("--root", default=os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                        help="Radice del repo")
    args = parser.parse_args()
    root = os.path.abspath(args.root)

    versions = {}

    # Fonte unica: packaging/version.json, array "version": [1, 3, 2]
    v = version_from_json(os.path.join(root, "packaging", "version.json"))
    if v:
        versions["packaging/version.json"] = v

    # bl_info in actd_build/actd_mods/actd_header.py: "version": (1, 3, 2)
    header_path = os.path.join(root, "actd_build", "actd_mods", "actd_header.py")
    v = extract_version(header_path, r'"version":\s*\((\d+),\s*(\d+),\s*(\d+)\)')
    if v:
        m = re.search(r'"version":\s*\((\d+),\s*(\d+),\s*(\d+)\)', _read(header_path))
        versions["actd_build/actd_mods/actd_header.py"] = f"{m.group(1)}.{m.group(2)}.{m.group(3)}"

    # Commento versione X.Y.Z in actd_build/auto_copy_transforms_def/__init__.py
    init_path = os.path.join(root, "actd_build", "auto_copy_transforms_def", "__init__.py")
    v = extract_version(init_path, r"versione\s+(\d+\.\d+\.\d+)")
    if v:
        versions["actd_build/auto_copy_transforms_def/__init__.py"] = v

    # packaging/blender_manifest.toml: version = "1.3.2"
    manifest_path = os.path.join(root, "packaging", "blender_manifest.toml")
    v = extract_version(manifest_path, r'^version\s*=\s*"(\d+\.\d+\.\d+)"')
    if v:
        versions["packaging/blender_manifest.toml"] = v

    # README.md badge: shields.io/badge/version-1.3.2-
    readme_path = os.path.join(root, "README.md")
    v = extract_version(readme_path, r"badge/version-(\d+\.\d+\.\d+)-")
    if v:
        versions["README.md (badge)"] = v
    # README.it.md badge
    v = extract_version(os.path.join(root, "README.it.md"), r"badge/version-(\d+\.\d+\.\d+)-")
    if v:
        versions["README.it.md (badge)"] = v

    # CHANGELOG.md: primo ## [x.y.z] (salta [Unreleased])
    v = version_first_changelog(os.path.join(root, "CHANGELOG.md"))
    if v:
        versions["CHANGELOG.md"] = v

    if not versions:
        print("VERSION_MISMATCH | reason=no version found in any file")
        return 1

    unique = set(versions.values())
    if len(unique) > 1:
        print("VERSION_MISMATCH | " + " | ".join(f"{k}={v}" for k, v in versions.items()))
        return 1

    version = next(iter(unique))
    print(f"VERSION_CHECK_OK | version={version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
