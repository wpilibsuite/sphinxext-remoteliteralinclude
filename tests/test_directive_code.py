"""Dedent tests mirroring upstream Sphinx ``test_directive_code`` tests.

Adapted to the remote reader: instead of local fixture files,
``requests.get`` is mocked to serve the contents of upstream's
``literal.inc`` and ``target.py`` testroots for remote URLs, and
``LiteralIncludeReader`` becomes ``RemoteLiteralIncludeReader``.
"""

import pytest
from docutils import nodes
from sphinx.config import Config

from sphinxext.remoteliteralinclude import RemoteLiteralIncludeReader

# Contents of upstream's tests/roots/test-directive-code/literal.inc
LITERAL_INC = (
    "# Literally included file using Python highlighting\n"
    "\n"
    'foo = "Including Unicode characters: üöä"\n'
    "\n"
    "class Foo:\n"
    "    pass\n"
    "\n"
    "class Bar:\n"
    "    def baz():\n"
    "        pass\n"
    "\n"
    "# comment after Bar class definition\n"
    "def bar(): pass\n"
).encode("utf8")

# Contents of upstream's tests/roots/test-directive-code/target.py
TARGET_PY = (
    "# Literally included file using Python highlighting\n"
    "\n"
    "foo = 'Including Unicode characters: üöä'\n"
    "\n"
    "\n"
    "class Foo:\n"
    "    pass\n"
    "\n"
    "\n"
    "class Bar:\n"
    "    def baz():\n"
    "        pass\n"
    "\n"
    "\n"
    "# comment after Bar class definition\n"
    "def bar(): pass\n"
    "\n"
    "\n"
    "def block_start_with_comment():\n"
    "    # Comment\n"
    "    return 1\n"
    "\n"
    "\n"
    "def block_start_with_blank():\n"
    "\n"
    "    return 1\n"
    "\n"
    "\n"
    "class Qux:\n"
    "\tdef quux(self):\n"
    "\t\tpass\n"
).encode("utf8")

# Remote content for the app-level dedent test: a 4-space indent,
# with the third line indented a further 4 spaces.
DEDENT_INC = (
    "    First line\n" "    Second line\n" "        Third line\n" "    Fourth line\n"
).encode("utf8")

LITERAL_URL = "https://example.com/literal.inc"
TARGET_URL = "https://example.com/target.py"
DEDENT_URL = "https://example.com/dedent.inc"


class FakeResponse:
    def __init__(self, content):
        self.content = content
        self.status_code = 200
        self.text = content.decode("utf8")

    def raise_for_status(self):
        pass


def mock_remote(monkeypatch, mapping):
    def fake_get(url, **kwargs):
        return FakeResponse(mapping[url])

    monkeypatch.setattr("sphinxext.remoteliteralinclude.requests.get", fake_get)


def make_reader(url, options):
    config = Config({}, {})
    config.add("remoteliteralinclude_max_retry_time", 5.0, "env", float)
    config.add("remoteliteralinclude_retry_time", 1.0, "env", float)
    return RemoteLiteralIncludeReader(url, options, config)


def warning_text(app):
    # Sphinx < 7 exposes the warning stream as ``app._warning``;
    # newer versions renamed it to ``app.warning``.
    warning = getattr(app, "warning", None)
    if warning is None:
        warning = getattr(app, "_warning", "")
    return warning.getvalue() if hasattr(warning, "getvalue") else str(warning)


# --- Upstream: test_LiteralIncludeReader_dedent ----------------------------


def test_LiteralIncludeReader_dedent(monkeypatch):
    mock_remote(monkeypatch, {LITERAL_URL: LITERAL_INC})

    # dedent: 2
    options = {"lines": "9-11", "dedent": 2}
    reader = make_reader(LITERAL_URL, options)
    content, _lines = reader.read()
    assert content == "  def baz():\n      pass\n\n"

    # dedent: 4
    options = {"lines": "9-11", "dedent": 4}
    reader = make_reader(LITERAL_URL, options)
    content, _lines = reader.read()
    assert content == "def baz():\n    pass\n\n"

    # dedent: 6
    options = {"lines": "9-11", "dedent": 6}
    reader = make_reader(LITERAL_URL, options)
    content, _lines = reader.read()
    assert content == "f baz():\n  pass\n\n"

    # dedent: None
    options = {"lines": "9-11", "dedent": None}
    reader = make_reader(LITERAL_URL, options)
    content, _lines = reader.read()
    assert content == "def baz():\n    pass\n\n"


# --- Upstream: test_LiteralIncludeReader_dedent_and_append_and_prepend ----


def test_LiteralIncludeReader_dedent_and_append_and_prepend(monkeypatch):
    mock_remote(monkeypatch, {LITERAL_URL: LITERAL_INC})

    # dedent: 2
    options = {
        "lines": "9-11",
        "dedent": 2,
        "prepend": "class Foo:",
        "append": "# comment",
    }
    reader = make_reader(LITERAL_URL, options)
    content, _lines = reader.read()
    assert content == "class Foo:\n  def baz():\n      pass\n\n# comment\n"


# --- Upstream: test_LiteralIncludeReader_tabwidth_dedent ------------------


def test_LiteralIncludeReader_tabwidth_dedent(monkeypatch):
    mock_remote(monkeypatch, {TARGET_URL: TARGET_PY})

    options = {"tab-width": 4, "dedent": 4, "pyobject": "Qux.quux"}
    reader = make_reader(TARGET_URL, options)
    content, _lines = reader.read()
    assert content == "def quux(self):\n    pass\n"


# --- Upstream: test_code_block_dedent (adapted to ``rli``) -----------------
#
# Upstream exercises ``code-block`` indentation fixation in a testroot;
# for ``rli`` the content comes from the remote file instead, so the
# same dedent options are applied to DEDENT_INC and the resulting
# texts are compared against upstream's expected indentations.


@pytest.mark.sphinx("dummy", testroot="directive-code")
def test_literalinclude_dedent(app, monkeypatch):
    mock_remote(monkeypatch, {DEDENT_URL: DEDENT_INC})

    app.build()
    # In particular, a bare ``:dedent:`` must not be an error.
    assert "invalid option value" not in warning_text(app)

    doctree = app.env.get_doctree("index")
    codeblocks = list(doctree.findall(nodes.literal_block))
    assert len(codeblocks) == 4

    text_0_indent = "First line\nSecond line\n    Third line\nFourth line\n"
    text_2_indent = "  First line\n  Second line\n      Third line\n  Fourth line\n"
    text_4_indent = (
        "    First line\n    Second line\n        Third line\n    Fourth line\n"
    )

    # No :dedent: option: content is included as-is.
    assert codeblocks[0].astext() == text_4_indent
    # :dedent: 2
    assert codeblocks[1].astext() == text_2_indent
    # :dedent: 0 (no-op)
    assert codeblocks[2].astext() == text_4_indent
    # :dedent: without argument auto-strips the common whitespace.
    assert codeblocks[3].astext() == text_0_indent
