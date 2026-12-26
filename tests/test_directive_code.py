"""Diff tests mirroring upstream Sphinx ``test_directive_code`` tests.

Adapted to the remote reader: instead of local fixture files,
``requests.get`` is mocked to serve the contents of upstream's
``literal.inc`` and ``literal-diff.inc`` testroots for remote URLs,
and ``LiteralIncludeReader`` becomes ``RemoteLiteralIncludeReader``.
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

# Contents of upstream's tests/roots/test-directive-code/literal-diff.inc
LITERAL_DIFF_INC = (
    "# Literally included file using Python highlighting\n"
    "\n"
    'foo = "Including Unicode characters: üöä"\n'
    "\n"
    "class Foo:\n"
    "    pass\n"
    "\n"
    "class Bar:\n"
    "    def baz(self):\n"
    "        pass\n"
    "\n"
    "# comment after Bar class\n"
    "def bar(): pass\n"
).encode("utf8")

LITERAL_URL = "https://example.com/literal.inc"
LITERAL_DIFF_URL = "https://example.com/literal-diff.inc"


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


def expected_diff(old_label, new_label):
    return (
        f"--- {old_label}\n"
        f"+++ {new_label}\n"
        "@@ -6,8 +6,8 @@\n"
        "     pass\n"
        " \n"
        " class Bar:\n"
        "-    def baz(self):\n"
        "+    def baz():\n"
        "         pass\n"
        " \n"
        "-# comment after Bar class\n"
        "+# comment after Bar class definition\n"
        " def bar(): pass\n"
    )


# --- Upstream: test_LiteralIncludeReader_diff -----------------------------


def test_LiteralIncludeReader_diff(monkeypatch):
    mock_remote(
        monkeypatch, {LITERAL_URL: LITERAL_INC, LITERAL_DIFF_URL: LITERAL_DIFF_INC}
    )

    options = {"diff": LITERAL_DIFF_URL}
    reader = make_reader(LITERAL_URL, options)
    content, _lines = reader.read()
    assert content == expected_diff(LITERAL_DIFF_URL, LITERAL_URL)


# --- App-level ``:diff:`` with a remote URL -------------------------------
#
# Upstream has no app-level diff test (its reader test passes a local
# path), but the directive-level conversion of the ``:diff:`` option
# must leave remote URLs untouched, so cover it here.


@pytest.mark.sphinx("dummy", testroot="directive-code")
def test_literalinclude_diff(app, monkeypatch):
    mock_remote(
        monkeypatch, {LITERAL_URL: LITERAL_INC, LITERAL_DIFF_URL: LITERAL_DIFF_INC}
    )

    app.build()
    assert "No connection adapters" not in warning_text(app)

    doctree = app.env.get_doctree("index")
    codeblocks = list(doctree.findall(nodes.literal_block))
    assert len(codeblocks) == 1
    assert codeblocks[0]["language"] == "udiff"
    assert codeblocks[0].astext() == expected_diff(LITERAL_DIFF_URL, LITERAL_URL)
