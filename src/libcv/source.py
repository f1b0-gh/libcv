"""Read a single CV document or the libcv subset of an OKF bundle."""

import re
import warnings
from collections.abc import Callable, Iterable, Iterator
from dataclasses import replace
from itertools import chain
from pathlib import Path
from typing import Literal
from urllib.parse import unquote, urlsplit

import yaml
from markdown_it import MarkdownIt

from .model import CV, Entry, Section

_md = MarkdownIt("commonmark", {"html": False})
_RESERVED = {"index.md", "log.md"}
_FIELDS = {
    "CV": set(),
    "Section": {"x-cv-page-break-before", "x-cv-keep-together"},
    "Entry": {
        "x-cv-section",
        "x-cv-organization",
        "x-cv-dates",
        "x-cv-details",
        "x-cv-keep-together",
    },
}
_Report = Callable[[str], None]


class _Loader(yaml.SafeLoader):
    """Keep words like 'No' and ISO dates as text, as in YAML 1.2."""


_Loader.yaml_implicit_resolvers = {
    letter: [
        (tag, pattern)
        for tag, pattern in rules
        if not tag.endswith((":bool", ":timestamp"))
    ]
    for letter, rules in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_implicit_resolver(
    "tag:yaml.org,2002:bool",
    re.compile(r"^(true|True|TRUE|false|False|FALSE)$"),
    list("tTfF"),
)


def _document(text: str) -> tuple[dict[str, object], str]:
    # Use the same physical lines for Markdown's token maps and our slices.
    lines = text.removeprefix("\ufeff").splitlines()
    if not lines or lines[0] != "---":
        return {}, "\n".join(lines)
    try:
        end = lines.index("---", 1)
    except ValueError as exc:
        raise ValueError("Unclosed YAML frontmatter") from exc
    try:
        data = yaml.load("\n".join(lines[1:end]), Loader=_Loader)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        location = f" at line {mark.line + 2}" if mark is not None else ""
        raise ValueError(f"Invalid YAML frontmatter{location}") from exc
    if isinstance(data, dict):
        return data, "\n".join(lines[end + 1 :])
    raise ValueError("Frontmatter must be a YAML mapping")


def _field(meta: dict[str, object], key: str, default: str = "") -> str:
    if key not in meta:
        return default
    value = meta[key]
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{key} must be a non-empty string")
    return value.strip()


def _flag(meta: dict[str, object], key: str, default: bool) -> bool:
    value = meta.get(key, default)
    if isinstance(value, bool):
        return value
    raise ValueError(f"{key} must be a boolean")


def _parts(body: str) -> Iterator[tuple[str, str, str]]:
    """Split at top-level headings only. Keep lists and quotations intact."""
    lines = body.split("\n")
    tokens = _md.parse(body)
    tag = title = ""
    start = 0
    for i, token in enumerate(tokens):
        if token.level or token.map is None:
            continue
        first, after = token.map
        if token.type == "hr":
            lines[first] = ""
        if token.type != "heading_open" or token.tag not in ("h1", "h2", "h3"):
            continue
        yield tag, title, "\n".join(lines[start:first]).rstrip()
        tag, title, start = token.tag, tokens[i + 1].content.strip(), after
        if not title:
            raise ValueError("Empty CV heading")
    yield tag, title, "\n".join(lines[start:]).rstrip()


def _placement(heading: str, *, default: bool) -> tuple[str, bool]:
    """Only consume a trailing pagination class on a section or entry heading."""
    match = re.search(r"\s+\{\.(keep-together|allow-breaks)\}$", heading)
    if match:
        return heading[: match.start()], match[1] == "keep-together"
    return heading, default


def _entry(heading: str, text: str) -> Entry:
    heading, keep = _placement(heading, default=True)
    title, _, organization = heading.partition(" · ")
    first, _, rest = text.partition("\n")
    match = re.fullmatch(r"\*\*([^*]+)\*\*(?:\s*\|\s*(.+))?\s*", first)
    if not match:
        return Entry(title, organization, body=text.strip(), keep_together=keep)
    details = tuple(x.strip() for x in (match[2] or "").split("·") if x.strip())
    return Entry(title, organization, match[1].strip(), details, rest.strip(), keep)


def _sections(parts: Iterator[tuple[str, str, str]]) -> tuple[Section, ...]:
    sections: list[Section] = []
    for tag, title, text in parts:
        if tag == "h2":
            title, keep = _placement(title, default=False)
            sections.append(Section(title, text.strip(), keep_together=keep))
        elif tag == "h3":
            if not sections:
                raise ValueError("An entry needs a section heading")
            current = sections[-1]
            sections[-1] = replace(
                current, entries=(*current.entries, _entry(title, text))
            )
        else:
            raise ValueError("Expected one name at the start of the CV")
    return tuple(sections)


def _split(body: str, title: str) -> tuple[str, str, Iterator[tuple[str, str, str]]]:
    """A leading H1 overrides the document title from frontmatter."""
    parts = _parts(body)
    _, _, intro = next(parts)
    first = next(parts, None)
    if first and first[0] == "h1":
        if intro:
            raise ValueError("Unexpected content before the first heading")
        _, title, intro = first
    elif first:
        parts = chain([first], parts)
    return title, intro, parts


def _parse(body: str, meta: dict[str, object]) -> CV:
    name, intro, parts = _split(body, _field(meta, "title"))
    if not name:
        raise ValueError("Provide a # Name heading or a title in frontmatter")
    header = tuple(line.strip() for line in intro.splitlines() if line.strip())
    return CV(name, header, _sections(parts), lang=_field(meta, "lang", "en"))


def parse_markdown(text: str) -> CV:
    """Parse UTF-8 Markdown content, with optional YAML frontmatter."""
    meta, body = _document(text)
    return _parse(body, meta)


def _index_paths(index: Path) -> Iterator[Path]:
    _, listing = _document(index.read_text(encoding="utf-8"))
    for token in _md.parse(listing):
        for child in token.children or ():
            if child.type != "link_open":
                continue
            try:
                url = urlsplit(str(child.attrGet("href")))
            except ValueError:
                continue
            path = unquote(url.path).lstrip("/")
            if not url.scheme and not url.netloc and "\0" not in path:
                yield index.parent / path


def _unindexed(root: Path) -> Iterator[Path]:
    for folder, directories, filenames in root.walk():
        directories[:] = [d for d in directories if not d.startswith(".")]
        yield from (folder / f for f in filenames if f.endswith(".md"))


def _concepts(root: Path, paths: Iterable[Path], report: _Report) -> Iterator[Path]:
    seen = set()
    for path in paths:
        if path.suffix != ".md" or path.name in _RESERVED:
            continue
        relative = path.relative_to(root)
        if any(part.startswith(".") for part in relative.parts):
            continue
        # Reject symlinks in any path component before opening a file.
        if path in seen or any(
            (root / p).is_symlink() for p in (*reversed(relative.parents), relative)
        ):
            continue
        seen.add(path)
        if path.is_file():
            yield path
        else:
            report(f"index.md: missing Markdown file {relative}")


def _section_document(
    meta: dict[str, object], title: str, body: str
) -> tuple[Section, ...]:
    title, intro, parts = _split(body, title)
    first, *others = _sections(chain([("h2", title, intro)], parts))
    first = replace(
        first,
        page_break_before=_flag(meta, "x-cv-page-break-before", False),
        keep_together=_flag(meta, "x-cv-keep-together", first.keep_together),
    )
    return (first, *others)


def _entry_document(meta: dict[str, object], title: str, body: str) -> Section:
    group = _field(meta, "x-cv-section")
    if not group:
        raise ValueError("An Entry needs x-cv-section")
    details = meta.get("x-cv-details", [])
    if not isinstance(details, list) or not all(
        isinstance(d, str) and d.strip() for d in details
    ):
        raise ValueError("x-cv-details must be a list of non-empty strings")
    entry = Entry(
        title,
        _field(meta, "x-cv-organization"),
        _field(meta, "x-cv-dates"),
        tuple(details),
        body.strip(),
        keep_together=_flag(meta, "x-cv-keep-together", True),
    )
    return Section(group, entries=(entry,))


def _grouped(sections: tuple[Section, ...]) -> tuple[Section, ...]:
    """Combine content for each heading, preserving the first occurrence."""
    groups: dict[str, Section] = {}
    for section in sections:
        previous = groups.get(section.title)
        if previous is not None:
            section = Section(
                section.title,
                "\n\n".join(filter(None, (previous.body, section.body))),
                previous.entries + section.entries,
                page_break_before=previous.page_break_before
                or section.page_break_before,
                keep_together=previous.keep_together or section.keep_together,
            )
        groups[section.title] = section
    return tuple(groups.values())


def _documents(
    root: Path, report: _Report
) -> Iterator[tuple[Path, dict[str, object], str]]:
    index = root / "index.md"
    if index.is_symlink():
        raise ValueError("Expected a regular index.md")
    indexed = index.is_file()
    paths = _index_paths(index) if indexed else sorted(_unindexed(root))
    for path in _concepts(root, paths, report):
        relative = path.relative_to(root)
        try:
            meta, body = _document(path.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise ValueError(f"{relative}: {exc}") from exc
        if indexed or "type" in meta:
            yield relative, meta, body


def _assemble(
    documents: Iterator[tuple[Path, dict[str, object], str]], report: _Report
) -> CV:
    cv = None
    sections: list[Section] = []
    for path, meta, body in documents:
        kind = meta.get("type")
        if not isinstance(kind, str) or kind not in _FIELDS:
            issue = "unknown" if "type" in meta else "missing"
            report(f"{path}: {issue} type, expected CV, Section or Entry")
            continue
        for key in meta:
            if (
                isinstance(key, str)
                and key.startswith("x-cv-")
                and key not in _FIELDS[kind]
            ):
                report(f"{path}: unsupported {kind} field {key}")
        try:
            match kind:
                case "CV":
                    if cv is not None:
                        raise ValueError("Select exactly one CV document")
                    cv = _parse(body, meta)
                case "Section":
                    sections.extend(
                        _section_document(meta, _field(meta, "title", path.stem), body)
                    )
                case "Entry":
                    sections.append(
                        _entry_document(meta, _field(meta, "title", path.stem), body)
                    )
        except ValueError as exc:
            raise ValueError(f"{path}: {exc}") from exc
    if cv is None:
        raise ValueError("The bundle needs one document with type: CV")
    return replace(cv, sections=_grouped((*cv.sections, *sections)))


def load_cv(
    source: str | Path,
    *,
    reader: Literal["python", "astrok"] = "python",
    strict: bool = False,
) -> CV:
    """Read a Markdown file, OKF bundle directory or root index.md."""

    def report(message: str) -> None:
        if strict:
            raise ValueError(message)
        warnings.warn(message, stacklevel=2)

    path = Path(source)
    if reader not in ("python", "astrok"):
        raise ValueError(f"Unknown CV reader: {reader}")
    if not path.is_dir() and path.name == "index.md":
        if not path.exists():
            raise FileNotFoundError(path)
        path = path.parent
    if reader == "astrok":
        from .astrok import documents

        if not path.is_dir():
            raise ValueError("Astrok expects an OKF directory or its index.md")
        return _assemble(documents(path.resolve(), report), report)
    if path.is_dir():
        return _assemble(_documents(path.resolve(), report), report)
    return parse_markdown(path.read_text(encoding="utf-8"))
