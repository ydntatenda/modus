import html

from app.core.pdf import _escape


def test_escape_neutralises_markup_and_quotes() -> None:
    raw = 'Fish & chips <b>"now"</b>'
    escaped = _escape(raw)
    assert "<" not in escaped and ">" not in escaped and '"' not in escaped
    assert html.unescape(escaped) == raw


def test_print_css_points_at_bundled_geist_fonts() -> None:
    from pathlib import Path
    from urllib.parse import urlparse
    import re

    from app.core.pdf import PRINT_CSS

    urls = re.findall(r'url\("([^"]+)"\)', PRINT_CSS)
    assert len(urls) == 4
    for url in urls:
        assert Path(urlparse(url).path).is_file(), url
    assert "Fraunces" not in PRINT_CSS and "serif;" not in PRINT_CSS.replace("sans-serif;", "")
