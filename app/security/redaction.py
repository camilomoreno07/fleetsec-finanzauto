"""Remove personal data and credentials from log values.

A person's name inside free text has no recognizable pattern, so events must carry it
in a named field such as ``full_name``.
"""

import re
from collections.abc import Mapping
from urllib.parse import parse_qsl

REDACTED = "[REDACTED]"

SENSITIVE_NAME = (
    r"(?:national[_-]?id|cedula|e?mail|phone|licen[sc]e|(?:full|first|last)[_-]?name"
    r"|passw(?:or)?d|secret|token|(?:api|export|integration)[_-]?key|authorization|cookie|\bfile\b)"
)
SENSITIVE_KEY = re.compile(SENSITIVE_NAME, re.IGNORECASE)

# Recognizable by their shape, in any text. The lookbehinds and bounded repetitions keep the
# matching time linear: a client controls this text and could otherwise stall the API.
VALUE_PATTERNS = re.compile(
    r"""
      (?<![\w.+-])[\w.+-]+(?:@|%40)[\w-]+\.[\w.-]+                  # email
    | (?<![\w-])eyJ[\w-]+\.[\w-]+\.[\w-]*                            # JWT
    | \bBearer\s+[^\s"',]+                                          # opaque token
    | (?<=://)[^\s/:@]+:[^\s/@]+(?=@)                               # URL credentials
    | \+\d[\d\s().-]{7,20}\d                                          # international phone
    | (?<!\d)\(?[36]\d{2}\)?[\s.-]?\d{3}[\s.-]?\d{2}[\s.-]?\d{2}(?!\d)  # Colombian phone
    | (?<![\d.])(?:\d{1,3}(?:[.,\s]\d{3}){2}|\d(?:[.,\s]\d{3}){3})(?!\.?\d)  # grouped ID number
    | \d{6,}                                                        # ID number or phone
    """,
    re.IGNORECASE | re.VERBOSE,
)

# PostgreSQL and Pydantic errors echo the rejected data until the end of the line.
ECHOED_DATA = re.compile(r"(Key \(.{1,200}?\)=|Failing row contains |input_value=).*")

# name=value, 'name': 'value' and similar.
NAMED_VALUE = re.compile(
    rf"""({SENSITIVE_NAME}[\w-]{{0,40}}["']?\s*[:=]\s*)"""
    r"""("(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|(?:Basic\s+)?[^\s,;&(){}\[\]"']+)""",
    re.IGNORECASE,
)


def redact_text(text: str) -> str:
    text = ECHOED_DATA.sub(rf"\1{REDACTED}", text)
    text = NAMED_VALUE.sub(rf"\1{REDACTED}", text)
    return VALUE_PATTERNS.sub(REDACTED, text)


def redact_query(query: str) -> str:
    """Decode a query string and redact it without hiding injection patterns.

    NAMED_VALUE is not applied to the values: an attacker could write ``password='...'``
    around a payload to keep it out of the logs.
    """
    return "&".join(
        f"{VALUE_PATTERNS.sub(REDACTED, name)}="
        + (REDACTED if SENSITIVE_KEY.search(name) else VALUE_PATTERNS.sub(REDACTED, value))
        for name, value in parse_qsl(query, keep_blank_values=True)
    )


def redact(value: object) -> object:
    if value is None or isinstance(value, bool):
        return value
    if isinstance(value, Mapping):
        return {
            redact_text(str(key)): REDACTED if SENSITIVE_KEY.search(str(key)) else redact(item)
            for key, item in value.items()
        }
    if isinstance(value, list | tuple | set | frozenset):
        return [redact(item) for item in value]
    text = str(value)
    redacted = redact_text(text)
    return value if isinstance(value, int | float) and redacted == text else redacted
