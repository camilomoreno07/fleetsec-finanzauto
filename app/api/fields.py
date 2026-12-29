"""Input types shared by the endpoints."""

from typing import Annotated

from pydantic import StringConstraints

# PostgreSQL rejects NUL characters, which would turn bad input into a 500.
Text = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True, min_length=1, max_length=120, pattern=r"^[^\x00-\x1f]+$"
    ),
]
