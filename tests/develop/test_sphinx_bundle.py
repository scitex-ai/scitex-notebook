"""Guard the bundled documentation navigation against missing icon fonts."""

import re
from pathlib import Path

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
