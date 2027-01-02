"""Sphinx configuration for scitex-notebook."""

import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.abspath("../../src"))

project = "scitex-notebook"
copyright = "2026, Yusuke Watanabe"
author = "Yusuke Watanabe"

try:
    from scitex_notebook import __version__

    release = __version__
    version = ".".join(release.split(".")[:2])
except ImportError:
    release = "0.1.0"
    version = "0.1"

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.autosummary",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "sphinx.ext.intersphinx",
]

templates_path = ["_templates"]
exclude_patterns = ["_build", "Thumbs.db", ".DS_Store"]

autodoc_mock_imports = ["scitex_clew", "mcp"]
autosummary_generate = True

# Link source listings back to the indexed implementation sections.
viewcode_follow_imported_members = False

html_theme = "sphinx_rtd_theme"
html_static_path = ["_static"]
html_css_files = ["font-free.css"]

html_theme_options = {
    "navigation_depth": 4,
    "titles_only": False,
}

intersphinx_mapping = {
    "python": ("https://docs.python.org/3", None),
}

napoleon_google_docstring = True
napoleon_numpy_docstring = True


def strip_theme_fonts(app, exception):
    """Ship the HTML navigation without downloadable fonts."""
    if exception is not None or app.builder.format != "html":
        return
    static = Path(app.outdir) / "_static"
    for stylesheet in static.rglob("*.css"):
        css = stylesheet.read_text(encoding="utf-8")
        font_free = re.sub(r"@font-face\s*\{[^{}]*\}", "", css)
        font_free = font_free.replace("FontAwesome", "system-ui, sans-serif")
        if font_free != css:
            stylesheet.write_text(font_free, encoding="utf-8")
    for asset in static.rglob("*"):
        if (
            asset.suffix in {".eot", ".otf", ".svg", ".ttf", ".woff", ".woff2"}
            and "fonts" in asset.parts
        ):
            asset.unlink()


def set_permalink_icon(app):
    # sphinx-rtd-theme sets a Font Awesome glyph during theme setup.
    app.config.html_permalinks_icon = "¶"


def setup(app):
    app.connect("builder-inited", set_permalink_icon)
    app.connect("build-finished", strip_theme_fonts)
