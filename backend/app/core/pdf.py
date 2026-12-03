"""Markdown -> styled HTML -> PDF via WeasyPrint.

The print CSS targets a clean, professional document in the Modus style:
letter-size paper, 1in margins, the bundled Geist type, sentence-case
headings, hairline rules, and a page number footer.
"""
import html
from datetime import date
from pathlib import Path

FONTS_DIR = Path(__file__).resolve().parent / "fonts"

# Geist is bundled (SIL Open Font Licence, see fonts/OFL.txt) so a PDF looks
# the same on every machine. Colours follow the app: one ink, hairlines,
# brand blue only for the logo accent and links.
PRINT_CSS = (
    """
@font-face { font-family: "Geist"; font-weight: 400; src: url("{regular}"); }
@font-face { font-family: "Geist"; font-weight: 500; src: url("{medium}"); }
@font-face { font-family: "Geist"; font-weight: 600; src: url("{semibold}"); }
@font-face { font-family: "Geist Mono"; font-weight: 400; src: url("{mono}"); }

@page {
  size: Letter;
  margin: 1in 1in 1.1in 1in;
  @bottom-center {
    content: "Page " counter(page) " of " counter(pages);
    font-family: "Geist", sans-serif;
    font-size: 8.5pt;
    color: #1d1d1fa3;
  }
}

@page:first {
  margin-top: 1in;
}

* {
  box-sizing: border-box;
}

html, body {
  font-family: "Geist", -apple-system, "Segoe UI", "Helvetica Neue", sans-serif;
  font-size: 10.5pt;
  line-height: 1.55;
  color: #1d1d1f;
  font-variant-numeric: tabular-nums;
}

.brand {
  display: flex;
  align-items: center;
  gap: 6pt;
  font-weight: 600;
  font-size: 11pt;
  letter-spacing: -0.035em;
  margin-bottom: 22pt;
}

.brand svg {
  width: 14pt;
  height: 14pt;
}

.cover-eyebrow {
  font-size: 9.5pt;
  color: #1d1d1fa3;
  margin-bottom: 2pt;
}

.cover-meta {
  font-size: 9pt;
  color: #1d1d1fa3;
  margin: 6pt 0 18pt;
  border-top: 0.75pt solid #1d1d1f14;
  padding-top: 8pt;
}

h1, h2, h3 {
  font-weight: 600;
  letter-spacing: -0.03em;
  line-height: 1.2;
}

h1 {
  font-size: 22pt;
  margin: 0 0 6pt 0;
}

h2 {
  font-size: 13.5pt;
  letter-spacing: -0.02em;
  margin: 22pt 0 8pt 0;
  page-break-after: avoid;
  break-after: avoid;
}

h3 {
  font-size: 11pt;
  letter-spacing: -0.01em;
  margin: 16pt 0 4pt 0;
  page-break-after: avoid;
  break-after: avoid;
  page-break-inside: avoid;
}

p {
  margin: 0 0 8pt 0;
  orphans: 3;
  widows: 3;
}

ul, ol {
  margin: 0 0 10pt 0;
  padding-left: 1.4em;
}

li {
  margin-bottom: 3pt;
}

li::marker {
  color: #1d1d1fa3;
}

strong {
  font-weight: 600;
}

em {
  font-style: italic;
}

code, pre {
  font-family: "Geist Mono", "SF Mono", Menlo, Consolas, monospace;
  font-size: 9pt;
}

code {
  background: #1d1d1f0d;
  padding: 1pt 4pt;
  border-radius: 3pt;
}

pre {
  background: #f5f5f7;
  border-radius: 6pt;
  padding: 10pt 12pt;
  page-break-inside: avoid;
  white-space: pre-wrap;
}

pre code {
  background: none;
  padding: 0;
}

blockquote {
  margin: 10pt 0;
  padding: 8pt 12pt;
  border-radius: 6pt;
  background: #f5f5f7;
  color: #1d1d1fa3;
  page-break-inside: avoid;
}

/* TODO callouts the SOP renderer emits. */
blockquote strong:first-child {
  color: #1d1d1f;
}

table {
  border-collapse: collapse;
  width: 100%;
  margin: 10pt 0;
  page-break-inside: avoid;
}

th, td {
  text-align: left;
  padding: 6pt 8pt 6pt 0;
  border-top: 0.75pt solid #1d1d1f14;
  font-size: 9.5pt;
  vertical-align: top;
}

th {
  font-weight: 400;
  color: #1d1d1fa3;
  border-top: 0;
}

a {
  color: #2e4fff;
  text-decoration: none;
}

hr {
  border: none;
  border-top: 0.75pt solid #1d1d1f14;
  margin: 16pt 0;
}

/* Try to keep each step block (### Step N) together. */
.sop-content h3 + p,
.sop-content h3 + ul,
.sop-content h3 + ol {
  page-break-before: avoid;
}
"""
    .replace("{regular}", (FONTS_DIR / "Geist-Regular.ttf").as_uri())
    .replace("{medium}", (FONTS_DIR / "Geist-Medium.ttf").as_uri())
    .replace("{semibold}", (FONTS_DIR / "Geist-SemiBold.ttf").as_uri())
    .replace("{mono}", (FONTS_DIR / "GeistMono-Regular.ttf").as_uri())
)

# The Modus mark (option B, "Path"), the same shape as frontend/src/components/Logo.tsx.
MARK_SVG = (
    '<svg viewBox="0 0 40 40" xmlns="http://www.w3.org/2000/svg">'
    '<path d="M8 30 L20 12 L32 30" fill="none" stroke="#1d1d1f" stroke-width="3.5" '
    'stroke-linecap="round" stroke-linejoin="round"/>'
    '<circle cx="8" cy="30" r="5" fill="#1d1d1f"/>'
    '<circle cx="20" cy="12" r="5" fill="#1d1d1f"/>'
    '<circle cx="32" cy="30" r="5" fill="#2e4fff"/>'
    "</svg>"
)


def markdown_to_pdf_bytes(
    markdown_text: str,
    title: str,
    unit: str,
    eyebrow: str = "Standard operating procedure",
) -> bytes:
    """Convert SOP markdown to a styled PDF and return the raw bytes.

    `markdown` and `weasyprint` are imported lazily so the module loads in
    environments where the WeasyPrint native deps (cairo/pango) aren't installed.
    The Dockerfile installs them for production; local dev without them only
    breaks if you actually hit this endpoint.
    """
    import markdown as md_lib  # noqa: PLC0415
    from weasyprint import HTML  # noqa: PLC0415

    html_body = md_lib.markdown(
        markdown_text,
        extensions=["extra", "sane_lists", "tables", "smarty"],
    )

    generated_on = date.today().isoformat()
    full_html = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{_escape(title)}</title>
<style>{PRINT_CSS}</style>
</head>
<body>
<div class="brand">{MARK_SVG}<span>modus</span></div>
<div class="cover-eyebrow">{_escape(eyebrow)}</div>
<div class="cover-meta">{_escape(unit)} &nbsp;·&nbsp; Generated {generated_on}</div>
<div class="sop-content">
{html_body}
</div>
</body>
</html>
"""

    return HTML(string=full_html).write_pdf()


def _escape(text: str) -> str:
    return html.escape(text, quote=True)
