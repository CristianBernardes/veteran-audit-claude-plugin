"""Keeps text that came from the audited project from acting inside the report."""

from __future__ import annotations

import re

# Code is shown as it is. Outside it, a remote image contacts a server and a tag or comment can hide findings.
CODE_OR_ACTIVE = re.compile(r"(?P<code>^```.*?^```|`[^`\n]+`)|!\[|<(?=[A-Za-z/!?])", re.M | re.S)


def inert(text: str) -> str:
    """The same Markdown, without images, HTML or comments."""

    def replace(match: re.Match[str]) -> str:
        if match["code"]:
            return match["code"]
        return "&lt;" if match[0] == "<" else "!\\["

    return CODE_OR_ACTIVE.sub(replace, text)


def one_line(text: str) -> str:
    """A field of a finding, which must not start a section of its own."""
    return " ".join(text.split())
