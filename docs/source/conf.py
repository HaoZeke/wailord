"""Settings of the manual. CITATION.cff and meerkat.toml give the rest."""

extensions = [
    "sphinx.ext.apidoc",
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.viewcode",
    "meerkat.sphinx_site",
]
project = html_title = "Wailord"

apidoc_modules = [
    {
        "path": "../../wailord",
        "destination": "source",
        "separate_modules": True,
    }
]
