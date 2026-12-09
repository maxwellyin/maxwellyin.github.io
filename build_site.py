#!/usr/bin/env python3
"""Build the static site pages and Field Notes.

Page sources live in _pages/. Each file has a front-matter block and the page
body only; the document shell comes from _templates/.

Usage:
    python3 build_site.py          # regenerate site pages and Field Notes
    python3 build_site.py --check  # fail if any generated page is stale
"""

from __future__ import annotations

import argparse
import html
import subprocess
import sys
from pathlib import Path

import sitegen

ROOT = Path(__file__).resolve().parent
PAGES_DIR = ROOT / "_pages"
REQUIRED_FIELDS = ("title", "description", "page", "nav")


def collect_pages(versions: dict[str, str]) -> dict[Path, str]:
    outputs: dict[Path, str] = {}
    for source in sorted(PAGES_DIR.rglob("*.html")):
        relative = source.relative_to(PAGES_DIR)
        meta, body = sitegen.parse_front_matter(
            source.read_text(encoding="utf-8"), source, REQUIRED_FIELDS
        )

        css_links = tuple(
            (part.strip(), "site")
            for part in str(meta.get("css", "")).split(",")
            if part.strip()
        )
        extra_head = str(meta.get("extra_head", "")).strip()
        keywords = str(meta.get("keywords", "")).strip()
        if keywords:
            keyword_meta = (
                f'  <meta name="keywords" content="{html.escape(keywords, quote=True)}"/>'
            )
            extra_head = f"{keyword_meta}\n{extra_head}".strip()

        outputs[ROOT / relative] = sitegen.render_page(
            page=str(meta["page"]),
            title=str(meta["title"]),
            description=str(meta["description"]),
            body=body,
            versions=versions,
            css=css_links,
            extra_head=extra_head,
            active=str(meta["nav"]),
        )
    if not outputs:
        raise SystemExit(f"No page sources found in {PAGES_DIR}")
    return outputs


def run_field_notes(check: bool) -> int:
    command = [sys.executable, str(ROOT / "field-notes" / "build.py")]
    if check:
        command.append("--check")
    return subprocess.call(command)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="only verify that generated pages match the sources and templates",
    )
    args = parser.parse_args()

    versions = sitegen.load_versions()
    site_status = sitegen.sync_outputs(collect_pages(versions), args.check)
    notes_status = run_field_notes(args.check)

    if args.check and (site_status or notes_status):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
