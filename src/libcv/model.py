"""CV data independent of filenames, language and output format."""

import re
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Entry:
    """One role, qualification or project. The body is Markdown."""

    title: str
    organization: str = ""
    dates: str = ""
    details: tuple[str, ...] = ()
    body: str = ""
    keep_together: bool = True

    @property
    def is_topic(self) -> bool:
        """A simple subheading needs no space for dates or badges."""
        return not (self.organization or self.dates or self.details)


@dataclass(frozen=True)
class Section:
    """Introductory Markdown followed by zero or more entries."""

    title: str
    body: str = ""
    entries: tuple[Entry, ...] = ()
    page_break_before: bool = False
    keep_together: bool = False


@dataclass(frozen=True)
class CV:
    """A name, lines of inline Markdown and ordered sections."""

    name: str
    header: tuple[str, ...] = ()
    sections: tuple[Section, ...] = ()
    lang: str = "en"

    def __post_init__(self) -> None:
        if not re.fullmatch(r"[a-zA-Z]{2,8}(?:-[a-zA-Z0-9]{1,8})*", self.lang):
            raise ValueError("Use a language tag such as en or fr-CA")


@dataclass(frozen=True)
class Theme:
    """RGB colors for both renderers, without a leading hash."""

    primary: str = "3D2B5C"
    accent: str = "C99A2A"

    def __post_init__(self) -> None:
        for color in (self.primary, self.accent):
            if not re.fullmatch(r"[a-fA-F0-9]{6}", color):
                raise ValueError("Colors must contain six hexadecimal digits")


DEFAULT_THEME = Theme()
Layout = Literal["classic", "modern"]
LAYOUTS: dict[Layout, Theme] = {
    "classic": DEFAULT_THEME,
    "modern": Theme(primary="20252B", accent="F3BC49"),
}
