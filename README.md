# maxwellyin.github.io

Personal site: home, projects, papers, and [Field Notes](https://maxwellyin.com/field-notes/).
It is plain static HTML/CSS/JS served by GitHub Pages, with no runtime build step.

## Site pages

The root pages (home, projects, contact, news) are generated from
`_pages/` and `_templates/` so the document head, navigation, and footer live
in one place.

```
_pages/                 page sources (HTML body + front matter)
_templates/
  page.html             document shell
  partials/head.html    shared head, fonts, styles, metadata
  partials/nav.html     shared navigation
  partials/footer.html  shared footer
build_site.py           builds the root pages and Field Notes
sitegen.py              shared parsing, rendering, and version helpers
```

Directories starting with `_` are ignored by GitHub Pages, so sources and
templates are not published.

Regenerate everything, or verify the committed output is current:

```sh
python3 build_site.py
python3 build_site.py --check
```

Editing a file in `_pages/` works the same way as adding a Field Notes source:
change the body or front matter, then run the build. The output keeps the same
URLs (`/`, `/projects`, `/contact`, `/news/`).

## Games

The light game pages share `games/game-shell.css` (Tetris and Minesweeper use
it directly; Gold Miner and Snake keep their own themes). The animated blob
background used by `/games/` and `/aurora/` lives in
`assets/blob-background.js`; each page only supplies a canvas, base fill, and
alpha values.

## Field Notes

Article pages and the Field Notes index are generated from shared templates so
layout changes happen in one place.

```
field-notes/
  _content/       article sources (Markdown or HTML fragment + front matter)
  _templates/     article.html and index.html shared templates
  build.py        generator
  versions.json   cache-busting versions used by the templates
  articles/       generated pages (committed, served by GitHub Pages)
  blog.css        article and index styles
```

Directories starting with `_` are ignored by GitHub Pages, so sources and
templates are not published.

### Add a note

1. Scaffold the source file:

   ```sh
   python3 field-notes/build.py --new my-note-slug
   ```

   This creates `field-notes/_content/my-note-slug.md`. The filename is the URL
   slug, so the note will live at `/field-notes/articles/my-note-slug/`.

2. Fill in the front matter and write the body. Required fields:

   | Field | Purpose |
   | --- | --- |
   | `title` | Page title and index card title |
   | `subtitle` | Full-width subtitle under the title |
   | `date` | Display date, e.g. `December 2026`; also controls sort order |
   | `description` | Search-engine and link-preview description |
   | `summary` | Paragraph shown on the Field Notes index card |
   | `tags` | Comma-separated index-card tags |

   Optional fields: `cover` (defaults to `previews/<slug>.webp`),
   `cover_alt`, `cover_width`/`cover_height`, `image_base`, `math: true`,
   `styles: |`, and `order` (tie-breaker for notes with the same date).
   `words` and `read` are computed from the body when omitted.

3. Add the cover at `field-notes/previews/<slug>.webp` and any figures under
   `field-notes/assets/article-images/<slug>/`.

4. Generate and preview:

   ```sh
   python3 build_site.py
   python3 -m http.server 8770
   # open http://localhost:8770/field-notes/
   ```

5. Commit both the source and the generated files:

   ```sh
   git add field-notes
   git commit -m "Add <title> note"
   git push
   ```

### Authoring details

- The table of contents is generated from every `<h2>`/`<h3>` with an `id`.
  Markdown headings get ids from Pandoc automatically; HTML fragments must
  include them.
- Markdown notes can use `![alt](figures/name.svg)` when `image_base` points at
  an asset directory. Figures and tables are normalized to the site's existing
  classes during the build.
- Math is rendered with KaTeX when `math: true`. Use `\( ... \)` for inline
  math and `\[ ... \]` for display math.
- Article-specific CSS goes in `styles: |`; shared styling belongs in
  `field-notes/blog.css`.
- `python3 build_site.py --check` exits non-zero if any generated page is
  stale. The GitHub Actions workflow runs the same check on every push.
- `python3 bump_version.py` refreshes asset cache-busting query strings and
  updates `field-notes/versions.json` so regenerated pages stay consistent.
