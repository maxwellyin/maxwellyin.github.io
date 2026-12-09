#!/usr/bin/env python3
"""Shared page shell for the static site.

Both the root-page builder and the Field Notes builder use this module so the
document head, navigation, footer, and asset versions stay in one place.
"""

from __future__ import annotations

import html
import json
import re
import textwrap
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TEMPLATE_DIR = ROOT / "_templates"
VERSIONS_FILE = ROOT / "field-notes" / "versions.json"

PLACEHOLDER_RE = re.compile(r"\{\{[A-Z_]+\}\}")


def load_versions() -> dict[str, str]:
    try:
        data = json.loads(VERSIONS_FILE.read_text(encoding="utf-8"))
        return {"site": str(data["site"]), "blog": str(data["blog"])}
    except (OSError, KeyError, ValueError) as exc:
        raise SystemExit(f"Cannot read {VERSIONS_FILE}: {exc}")


def parse_front_matter(
    text: str, source: Path, required: tuple[str, ...] = ()
) -> tuple[dict[str, object], str]:
    if not text.startswith("---\n"):
        raise SystemExit(f"{source}: missing front matter (file must start with '---')")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise SystemExit(f"{source}: front matter is not closed with '---'")

    raw = text[4:end]
    body = text[end + 5 :].strip("\n")
    meta: dict[str, object] = {}
    lines = raw.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
            continue
        if ":" not in line:
            raise SystemExit(f"{source}: invalid front-matter line: {line!r}")
        key, value = line.split(":", 1)
        key = key.strip()
        value = value.strip()
        if value == "|":
            i += 1
            block: list[str] = []
            while i < len(lines):
                nxt = lines[i]
                if nxt.strip() == "" or nxt.startswith((" ", "\t")):
                    block.append(nxt)
                    i += 1
                    continue
                break
            meta[key] = textwrap.dedent("\n".join(block)).strip("\n")
            continue
        meta[key] = value
        i += 1

    for field in required:
        if field not in meta or meta[field] == "":
            raise SystemExit(f"{source}: missing required front-matter field {field!r}")

    return meta, body


def asset_url(path: str, version_key: str, versions: dict[str, str]) -> str:
    if path.startswith(("http://", "https://", "//")):
        return path
    return f"{path}?v={versions[version_key]}"


def site_script(versions: dict[str, str]) -> str:
    return f'  <script src="/assets/site-shell.js?v={versions["site"]}"></script>'


def render_page(
    *,
    page: str,
    title: str,
    description: str,
    body: str,
    versions: dict[str, str],
    css: tuple[tuple[str, str | None], ...] = (),
    extra_head: str = "",
    scripts: str | None = None,
    active: str | None = None,
) -> str:
    head = (TEMPLATE_DIR / "partials" / "head.html").read_text(encoding="utf-8")
    nav = (TEMPLATE_DIR / "partials" / "nav.html").read_text(encoding="utf-8")
    footer = (TEMPLATE_DIR / "partials" / "footer.html").read_text(encoding="utf-8")
    shell = (TEMPLATE_DIR / "page.html").read_text(encoding="utf-8")

    css_links = "\n".join(
        f'  <link rel="stylesheet" href="{html.escape(href if key is None else asset_url(href, key, versions), quote=True)}"/>'
        for href, key in css
    )
    head = head.replace("{{TITLE}}", html.escape(title))
    head = head.replace("{{DESCRIPTION}}", html.escape(description, quote=True))
    head = head.replace("{{SITE_VERSION}}", versions["site"])
    head = head.replace("{{CSS_LINKS}}", css_links)
    head = head.replace("{{EXTRA_HEAD}}", extra_head.strip())
    head = re.sub(r"\n{3,}", "\n\n", head)
    _check_placeholders(head, "head")

    active_map = {
        "home": "HOME",
        "projects": "PROJECTS",
        "field-notes": "NOTES",
        "contact": "CONTACT",
    }
    for key in ("HOME", "PROJECTS", "NOTES", "CONTACT"):
        nav = nav.replace(
            "{{" + key + "_ACTIVE}}",
            ' class="active"' if active_map.get(active or "") == key else "",
        )
    _check_placeholders(nav, "nav")

    shell = shell.replace("{{HEAD}}", head.rstrip("\n"))
    shell = shell.replace("{{NAV}}", nav)
    shell = shell.replace("{{FOOTER}}", footer)
    shell = shell.replace("{{PAGE}}", html.escape(page, quote=True))
    shell = shell.replace("{{SCRIPTS}}", scripts if scripts is not None else site_script(versions))
    shell = shell.replace("{{BODY}}", body)
    return shell


def _check_placeholders(text: str, label: str) -> None:
    match = PLACEHOLDER_RE.search(text)
    if match:
        raise SystemExit(f"{label}: unresolved template placeholder {match.group(0)}")


def sync_outputs(outputs: dict[Path, str], check: bool) -> int:
    stale: list[Path] = []
    for path, rendered in outputs.items():
        current = path.read_text(encoding="utf-8") if path.exists() else None
        if current == rendered:
            continue
        stale.append(path)
        if not check:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(rendered, encoding="utf-8")
            print(f"wrote {path.relative_to(ROOT)}")

    if check:
        if stale:
            print("Generated files are out of date:")
            for path in stale:
                print(f"  {path.relative_to(ROOT)}")
            print("Run: python3 build_site.py")
            return 1
        print("Generated pages are up to date.")
        return 0

    if not stale:
        print("Generated pages are already up to date.")
    return 0
