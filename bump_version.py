#!/usr/bin/env python3
"""Bump asset cache-busting query strings across the static site.

The site and Field Notes builds read the same version from
field-notes/versions.json, so they stay in sync when pages are regenerated.
"""

from __future__ import annotations

import datetime
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSIONS_FILE = ROOT / "field-notes" / "versions.json"
VERSION_RE = re.compile(r"(\?v=)[0-9A-Za-z_-]+")
SKIP_DIRS = {".git", ".venv", ".venv-field-notes", "node_modules", "__pycache__"}


def main() -> int:
    new_version = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%d%H%M%S")
    print(f"Bumping version query parameters to: ?v={new_version}")

    changed = 0
    for path in ROOT.rglob("*"):
        if not path.is_file() or path.suffix not in {".html", ".css"}:
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        content = path.read_text(encoding="utf-8")
        updated = VERSION_RE.sub(rf"\g<1>{new_version}", content)
        if updated != content:
            path.write_text(updated, encoding="utf-8")
            print(f"Updated: {path.relative_to(ROOT)}")
            changed += 1

    versions = {"site": new_version, "blog": new_version}
    VERSIONS_FILE.write_text(json.dumps(versions, indent=2) + "\n", encoding="utf-8")
    print(f"Updated: {VERSIONS_FILE.relative_to(ROOT)}")
    print(f"Successfully updated {changed} files.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
