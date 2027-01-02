"""Verify the assets and navigation of the bundled documentation."""

import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

import pytest

BUNDLE = Path(__file__).resolve().parents[2] / "src/scitex_notebook/_sphinx_html"


@pytest.mark.parametrize(
    "page",
    sorted(BUNDLE.rglob("*.html")),
    ids=lambda path: str(path.relative_to(BUNDLE)),
)
def test_bundled_page_has_a_labelled_mobile_button_with_an_icon(page):
    # Arrange
    html = page.read_text(encoding="utf-8")

    # Act
    menu = re.search(
        r'<button[^>]*data-toggle="wy-nav-top"[^>]*aria-label="[^"]+"[^>]*>'
        r"\s*<svg\b[^>]*>\s*<path\b[^>]*>\s*</svg>\s*</button>",
        html,
    )

    # Assert
    assert menu is not None


def test_bundled_navigation_has_no_downloadable_font_declarations():
    # Arrange
    stylesheets = (BUNDLE / "_static").rglob("*.css")

    # Act
    declarations = [
        path.name
        for path in stylesheets
        if "@font-face" in path.read_text(encoding="utf-8")
    ]

    # Assert
    assert declarations == []


def test_bundled_pages_load_the_navigation_stylesheet():
    # Arrange
    pages = BUNDLE.rglob("*.html")

    # Act
    unstyled = [
        page.name
        for page in pages
        if not re.search(
            r'<link\b[^>]*href="[^"]*/font-free\.css(?:\?[^"]*)?"',
            page.read_text(encoding="utf-8"),
        )
    ]

    # Assert
    assert unstyled == []


def test_bundled_pages_use_text_permalinks():
    # Arrange
    pages = BUNDLE.rglob("*.html")

    # Act
    icon_only_pages = [
        page.name
        for page in pages
        if re.search(r"[\ue000-\uf8ff]", page.read_text(encoding="utf-8"))
    ]

    # Assert
    assert icon_only_pages == []


class LocalLinks(HTMLParser):
    """Collect relative file references from a bundled HTML page."""

    def __init__(self):
        super().__init__()
        self.links = set()
        self.anchors = set()

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in {"href", "src"} and value:
                link = urlsplit(value)
                if not (link.scheme or link.netloc):
                    self.links.add((unquote(link.path), unquote(link.fragment)))
            if name == "id" or (tag == "a" and name == "name"):
                self.anchors.add(value)


@pytest.fixture(scope="module")
def bundled_pages():
    pages = {}
    for path in BUNDLE.rglob("*.html"):
        parsed = LocalLinks()
        parsed.feed(path.read_text(encoding="utf-8"))
        pages[path.resolve()] = parsed
    return pages


@pytest.mark.parametrize(
    "page",
    sorted(BUNDLE.rglob("*.html")),
    ids=lambda path: str(path.relative_to(BUNDLE)),
)
def test_bundled_page_references_existing_local_targets(page, bundled_pages):
    # Arrange
    missing = []

    # Act
    for path, anchor in sorted(bundled_pages[page].links):
        target = (page.parent / path).resolve() if path else page
        if not target.is_file() or (
            anchor
            and target in bundled_pages
            and anchor not in bundled_pages[target].anchors
        ):
            missing.append((path, anchor))

    # Assert
    assert missing == []


def test_bundled_index_has_both_toggle_icons():
    # Arrange
    static = BUNDLE / "_static"

    # Act
    missing = [
        name for name in ("minus.png", "plus.png") if not (static / name).is_file()
    ]

    # Assert
    assert missing == []
