#!/usr/bin/env python3
"""Generate Field Notes article pages and the index from shared templates.

Usage:
    python3 field-notes/build.py             # regenerate all pages
    python3 field-notes/build.py --check     # fail if generated files are stale
    python3 field-notes/build.py --new SLUG  # scaffold a new Markdown note

Content lives in field-notes/_content/. Each file is either:

  * a Markdown file (.md) with a front-matter block, or
  * an HTML fragment (.html) with a front-matter block.

The filename is the article slug. Notes are ordered newest first by their
`date` field, so adding a note never requires editing the others.

Images referenced as `figures/...` in Markdown are rewritten to the
`image_base` path from the front matter. Run from anywhere; paths are
resolved relative to this file.
"""

from __future__ import annotations

import argparse
import datetime
import html
import math
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))
import sitegen  # noqa: E402

CONTENT_DIR = ROOT / "_content"
TEMPLATE_DIR = ROOT / "_templates"
ARTICLES_DIR = ROOT / "articles"

REQUIRED_FIELDS = (
    "title",
    "subtitle",
    "date",
    "description",
    "summary",
    "tags",
)

MONTHS = {
    "january": 1,
    "february": 2,
    "march": 3,
    "april": 4,
    "may": 5,
    "june": 6,
    "july": 7,
    "august": 8,
    "september": 9,
    "october": 10,
    "november": 11,
    "december": 12,
}

DATE_RE = re.compile(
    r"^(?P<month>" + "|".join(MONTHS) + r")\s+(?:(?P<day>\d{1,2}),?\s+)?(?P<year>\d{4})$",
    re.I,
)

WORDS_PER_MINUTE = 220

KATEX_CSS = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css"

MATH_SCRIPTS = """  <script defer crossorigin="anonymous" src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
  <script defer crossorigin="anonymous" src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js"></script>
  <script>
    window.addEventListener('DOMContentLoaded', function () {
      if (!window.renderMathInElement) return;
      renderMathInElement(document.querySelector('.article-card'), {
        delimiters: [
          { left: '\\\\[', right: '\\\\]', display: true },
          { left: '\\\\(', right: '\\\\)', display: false }
        ],
        throwOnError: false
      });
    });
  </script>"""


def parse_date(value: str) -> tuple[int, int] | None:
    match = DATE_RE.match(value.strip())
    if not match:
        return None
    return int(match.group("year")), MONTHS[match.group("month").lower()]


def count_words(body: str) -> int:
    text = html.unescape(re.sub(r"<[^>]+>", " ", body))
    return len(re.findall(r"\S+", text))


def apply_defaults(slug: str, meta: dict[str, object], body: str) -> None:
    meta.setdefault("cover", f"previews/{slug}.webp")
    meta.setdefault("cover_alt", meta["title"])

    words = count_words(body)
    if not meta.get("words"):
        meta["words"] = f"{words:,} words"
    if not meta.get("read"):
        minutes = max(1, math.ceil(words / WORDS_PER_MINUTE))
        meta["read"] = f"{minutes} min read"


def markdown_to_html(md: str, meta: dict[str, object], source: Path) -> str:
    with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as tmp:
        tmp.write(md)
        tmp_path = Path(tmp.name)
    try:
        proc = subprocess.run(
            [
                "pandoc",
                str(tmp_path),
                "--from",
                "markdown+smart",
                "--to",
                "html5",
                "--wrap=none",
                "--syntax-highlighting=none",
                "--mathjax",
            ],
            capture_output=True,
            text=True,
        )
    except FileNotFoundError:
        raise SystemExit("pandoc is required to build Markdown content but was not found")
    finally:
        tmp_path.unlink(missing_ok=True)

    if proc.returncode != 0:
        raise SystemExit(f"{source}: pandoc failed:\n{proc.stderr.strip()}")

    out = proc.stdout.strip()

    def figure(match: re.Match[str]) -> str:
        src, alt, caption = match.group(1), match.group(2), match.group(3)
        return (
            '<figure><img alt="%s" loading="lazy" src="%s"/>'
            "<figcaption>%s</figcaption></figure>" % (alt, src, caption)
        )

    out = re.sub(
        r'<figure>\s*<img src="([^"]+)" alt="([^"]*)" />\s*'
        r"<figcaption[^>]*>.*?</figcaption>\s*</figure>\s*"
        r"<p><em>(Figure \d+\..*?)</em></p>",
        figure,
        out,
        flags=re.S,
    )

    return out


def normalize_html(out: str, meta: dict[str, object]) -> str:
    """Apply the shared structure and asset rules to any article fragment.

    Sources may be Markdown or hand-written HTML; both end up wrapped in the
    same table container and share the same image handling.
    """
    out = re.sub(
        r'<div class="table-container">\s*(<table\b.*?</table>)\s*</div>',
        r"\1",
        out,
        flags=re.S,
    )

    def open_table(match: re.Match[str]) -> str:
        attrs = match.group(1)
        if not re.search(r'class="[^"]*\bdata-table\b', attrs):
            attrs = ' class="data-table"' + attrs
        return '<div class="table-container"><table%s>' % attrs

    out = re.sub(r"<table\b([^>]*)>", open_table, out)
    out = out.replace("</table>", "</table></div>")
    out = re.sub(r"<colgroup>.*?</colgroup>\s*", "", out, flags=re.S)
    out = re.sub(r'\s+style="text-align: [^"]*"', "", out)

    image_base = str(meta.get("image_base", "")).strip()
    image_prefix = str(meta.get("image_prefix", "figures/")).strip()
    if image_base:
        out = out.replace(f'src="{image_prefix}', f'src="{image_base}')

    out = re.sub(r"<img (?![^>]*\bloading=)", '<img loading="lazy" ', out)
    return out


def build_toc(body: str) -> str:
    items: list[str] = []
    for match in re.finditer(r'<h([23]) id="([^"]+)">(.*?)</h\1>', body, re.S):
        level, anchor, text = match.groups()
        text = re.sub(r"<[^>]+>", "", text).strip()
        css_class = ' class="toc-sub"' if level == "3" else ""
        items.append(f'<li{css_class}><a href="#{anchor}">{text}</a></li>')
    return '<ul class="toc">' + "".join(items) + "</ul>"


def render_article(slug: str, meta: dict[str, object], body: str, versions: dict[str, str]) -> str:
    template = (TEMPLATE_DIR / "article.html").read_text(encoding="utf-8")
    values = {
        "TITLE": html.escape(str(meta["title"])),
        "SUBTITLE": html.escape(str(meta["subtitle"])),
        "DATE": html.escape(str(meta["date"])),
        "READ": html.escape(str(meta["read"])),
        "WORDS": html.escape(str(meta["words"])),
        "BODY": body,
        "TOC": build_toc(body),
    }
    for key, value in values.items():
        template = template.replace("{{" + key + "}}", value)
    if re.search(r"\{\{[A-Z_]+\}\}", template):
        raise SystemExit(f"{slug}: unresolved template placeholder")

    extra_head = ""
    styles = str(meta.get("styles", "")).strip()
    if styles:
        indented = "\n".join("    " + line for line in styles.splitlines())
        extra_head += f"  <style>\n{indented}\n  </style>"

    scripts = MATH_SCRIPTS if meta["math"] else ""
    site_script = sitegen.site_script(versions)
    scripts = f"{scripts}\n{site_script}" if scripts else site_script

    css: tuple[tuple[str, str | None], ...] = (("/field-notes/blog.css", "blog"),)
    if meta["math"]:
        css += ((KATEX_CSS, None),)

    return sitegen.render_page(
        page="field-notes",
        title=f'{meta["title"]} - Field Notes - Maxwell J. Yin',
        description=str(meta["description"]),
        body=template,
        versions=versions,
        css=css,
        extra_head=extra_head,
        scripts=scripts,
        active="field-notes",
    )


def render_card(slug: str, meta: dict[str, object]) -> str:
    tags = "".join(
        f'<span class="tag">{html.escape(tag)}</span>' for tag in meta["tags"]  # type: ignore[union-attr]
    )
    return f"""      <article class="index-card">
        <div class="index-cover">
          <img src="{html.escape(str(meta['cover']))}" width="{meta['cover_width']}" height="{meta['cover_height']}" alt="{html.escape(str(meta['cover_alt']), quote=True)}" />
        </div>
        <div class="index-body">
          <div class="meta-line">{html.escape(str(meta['date']))} · {html.escape(str(meta['read']))}</div>
          <h2 class="card-title">{html.escape(str(meta['title']))}</h2>
          <p>{html.escape(str(meta['summary']))}</p>
          <div class="tag-row">{tags}</div>
          <div class="actions">
            <a class="button primary" href="articles/{slug}/index.html">Read Article</a>
          </div>
        </div>
      </article>"""


def render_index(entries: list[tuple[str, dict[str, object]]], versions: dict[str, str]) -> str:
    template = (TEMPLATE_DIR / "index.html").read_text(encoding="utf-8")
    cards = "\n\n".join(render_card(slug, meta) for slug, meta in entries)
    template = template.replace("{{CARDS}}", cards)
    if re.search(r"\{\{[A-Z_]+\}\}", template):
        raise SystemExit("index: unresolved template placeholder")
    return sitegen.render_page(
        page="field-notes",
        title="Field Notes - Maxwell J. Yin",
        description=(
            "Long-form technical notes, research reproductions, and architecture "
            "analysis by Maxwell J. Yin."
        ),
        body=template,
        versions=versions,
        css=(("/field-notes/blog.css", "blog"),),
        active="field-notes",
    )


def collect() -> list[tuple[str, dict[str, object], str]]:
    entries: list[tuple[str, dict[str, object], str]] = []
    for source in sorted(CONTENT_DIR.iterdir()):
        if source.suffix.lower() not in {".md", ".html"}:
            continue
        text = source.read_text(encoding="utf-8")
        meta, body = sitegen.parse_front_matter(text, source, REQUIRED_FIELDS)

        tags = meta.get("tags")
        if isinstance(tags, str):
            meta["tags"] = [part.strip() for part in tags.split(",") if part.strip()]

        if not parse_date(str(meta["date"])):
            raise SystemExit(
                f"{source}: invalid date {meta['date']!r}; use e.g. 'December 2026'"
            )

        meta["order"] = int(str(meta.get("order", 10**9)))
        meta["math"] = str(meta.get("math", "false")).lower() == "true"
        meta["cover_width"] = int(str(meta.get("cover_width", "1024")))
        meta["cover_height"] = int(str(meta.get("cover_height", "1536")))

        if source.suffix.lower() == ".md":
            body = markdown_to_html(body, meta, source)
        body = normalize_html(body, meta)
        apply_defaults(source.stem, meta, body)
        validate_body(source.stem, body)
        entries.append((source.stem, meta, body))
    if not entries:
        raise SystemExit(f"No content files found in {CONTENT_DIR}")

    def sort_key(item: tuple[str, dict[str, object], str]) -> tuple[int, int, int, str]:
        slug, meta, _ = item
        year, month = parse_date(str(meta["date"])) or (0, 0)
        return (-year, -month, int(str(meta["order"])), slug)

    entries.sort(key=sort_key)
    return entries


def validate_body(slug: str, body: str) -> None:
    article_dir = ARTICLES_DIR / slug
    ids: list[str] = []
    for match in re.finditer(r"<h([23])\b([^>]*)>(.*?)</h\1>", body, re.S):
        attrs, text = match.group(2), match.group(3)
        heading_id = re.search(r'\bid="([^"]+)"', attrs)
        if not heading_id:
            label = re.sub(r"<[^>]+>", "", text).strip()
            raise SystemExit(
                f"{slug}: heading {label[:60]!r} is missing an id; "
                "the table of contents needs explicit anchors"
            )
        if heading_id.group(1) in ids:
            raise SystemExit(f"{slug}: duplicate heading id {heading_id.group(1)!r}")
        ids.append(heading_id.group(1))

    for match in re.finditer(r'<img\b[^>]*\bsrc="([^"]+)"', body):
        src = match.group(1)
        if src.startswith(("http://", "https://", "data:", "//")):
            continue
        path = (
            ROOT.parent / src.lstrip("/")
            if src.startswith("/")
            else (article_dir / src).resolve()
        )
        if not path.is_file():
            raise SystemExit(f"{slug}: missing image {src!r} (resolved to {path})")


def scaffold(slug: str) -> Path:
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", slug):
        raise SystemExit("Slug must be lowercase letters, digits, and hyphens")
    path = CONTENT_DIR / f"{slug}.md"
    if path.exists():
        raise SystemExit(f"{path} already exists")
    today = datetime.date.today()
    front_matter = f"""---
title: Title of the note
subtitle: One-sentence subtitle shown under the title.
date: {today.strftime('%B %Y')}
description: One-sentence description used for search engines and link previews.
summary: Two or three sentences shown on the Field Notes index card.
cover: previews/{slug}.webp
cover_alt: Describe the cover image for screen readers
image_base: ../../assets/article-images/{slug}/
tags: Topic One, Topic Two
---

Opening paragraph. The page title, subtitle, and metadata come from the
front matter above.

## First section

Write the note in Markdown. Include `figures/example.svg` images after
placing them in the article's image directory.

## Second section

Display math uses `\\[ ... \\]`; inline math uses `\\( ... \\)`.
"""
    path.write_text(front_matter, encoding="utf-8")
    print(f"wrote {path.relative_to(ROOT.parent)}")
    print("Next: add the cover image, then run python3 build_site.py")
    return path


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check",
        action="store_true",
        help="only verify that generated files match the templates and content",
    )
    parser.add_argument(
        "--new",
        metavar="SLUG",
        help="scaffold a new Markdown note in _content/",
    )
    args = parser.parse_args()

    if args.new:
        scaffold(args.new)
        return 0

    versions = sitegen.load_versions()
    entries = collect()

    outputs: dict[Path, str] = {}
    for slug, meta, body in entries:
        outputs[ARTICLES_DIR / slug / "index.html"] = render_article(slug, meta, body, versions)
        cover = ROOT / str(meta["cover"])
        if not cover.is_file():
            print(f"warning: {slug}: cover image not found: {cover}", file=sys.stderr)
    outputs[ROOT / "index.html"] = render_index(
        [(slug, meta) for slug, meta, _ in entries], versions
    )

    return sitegen.sync_outputs(outputs, args.check)


if __name__ == "__main__":
    sys.exit(main())
