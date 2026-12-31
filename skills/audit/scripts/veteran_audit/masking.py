"""Hides credential values in any text before it is shown or saved.

Pattern matching is a best effort: it lowers the risk of a leak, it does not remove it.
"""

from __future__ import annotations

import re

KNOWN_FORMATS = [
    ("private-key", r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)"),
    ("aws-access-key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"),
    ("github-token", r"\b(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,})"),
    ("gitlab-token", r"\bglpat-[A-Za-z0-9_-]{16,}"),
    ("slack-token", r"\bxox[abeoprs]-[A-Za-z0-9-]{10,}"),
    ("google-api-key", r"\bAIza[0-9A-Za-z_-]{35}"),
    ("api-key", r"\b(?:sk|rk|pk)[-_][A-Za-z0-9_-]{16,}"),
    ("jwt", r"\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]*"),
]

# English, Portuguese and Spanish names, alone or as part of a longer name such as DB_PASSWORD.
# The start of the longer name is left out and every repetition has a limit, so no text can make the search hang.
SENSITIVE_NAME = (
    r"(?:password|passwd|pwd|senha|contrase(?:n|ñ)a|secret|segredo|token|api[_-]?key"
    r"|access[_-]?key|private[_-]?key|credential)[\w.-]{0,64}"
)
SPACES = r"\s{0,20}"

URL_PASSWORD = re.compile(r"(\b[a-z][a-z0-9+.-]{0,20}://[^\s:/@]{0,256}:)[^\s@]{1,512}(?=@)", re.IGNORECASE)
QUOTED_VALUE = re.compile(
    rf"""({SENSITIVE_NAME}["']?\]?{SPACES}(?:=>|:=|[:=]){SPACES})(["'`])(?!\[REDACTED)[^"'`\n]{{4,}}\2""",
    re.IGNORECASE,
)
# KEY=value as in .env files. Code such as `token = request.token` has spaces and is left alone.
ENV_VALUE = re.compile(rf"""({SENSITIVE_NAME}=)(?!\[REDACTED)[^\s"'`=<>(){{}}\[\],;]{{6,}}""", re.IGNORECASE)


def mask(text: str) -> str:
    for name, pattern in KNOWN_FORMATS:
        text = re.sub(pattern, f"[REDACTED:{name}]", text)
    text = URL_PASSWORD.sub(r"\1[REDACTED:password]", text)
    text = QUOTED_VALUE.sub(r"\1\2[REDACTED:value]\2", text)
    return ENV_VALUE.sub(r"\1[REDACTED:value]", text)
