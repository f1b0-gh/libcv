"""Pure text rendering, apart from packaged layouts and an optional portrait."""

import re
from base64 import b64encode
from html import escape
from importlib.resources import files
from pathlib import Path

from .markup import Markup, html, latex, tex_escape
from .model import CV, LAYOUTS, Entry, Layout, Section, Theme


def _layout(extension: str, layout: Layout, theme: Theme | None) -> str:
    if layout not in LAYOUTS:
        raise ValueError(f"Unknown layout: {layout}")
    theme = theme or LAYOUTS[layout]
    template = "".join(
        files("libcv").joinpath(f"{name}.{extension}").read_text(encoding="utf-8")
        for name in ("layout", layout)
    )
    if "@ORG@" in template:
        # Match the classic TeX heading's accent!55!white.
        tint = bytes(round(0.55 * c + 0.45 * 255) for c in bytes.fromhex(theme.accent))
        template = template.replace("@ORG@", tint.hex())
    return template.replace("@PRIMARY@", theme.primary).replace(
        "@ACCENT@", theme.accent
    )


def photo_type(path: Path) -> str:
    if path.suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        raise ValueError("Use a JPEG or PNG portrait")
    return "png" if path.suffix.lower() == ".png" else "jpeg"


def _keep_heading(section: Section) -> bool:
    """Include the heading in the first entry's height when no intro separates them."""
    return (
        not section.body and bool(section.entries) and section.entries[0].keep_together
    )


def _metadata(entry: Entry, markup: Markup) -> str:
    """Organization, first detail (typically a city) and further details."""
    location = ", ".join(
        markup.inline(s) for s in (entry.organization, *entry.details[:1]) if s
    )
    rest = [markup.inline(s) for s in entry.details[1:] if s]
    return markup.escape(" · ").join(filter(None, [location, *rest]))


def _latex_entry(entry: Entry, layout: Layout) -> list[str]:
    title = latex.inline(entry.title)
    body = latex.body(entry.body, mark_results=layout == "modern")
    if entry.is_topic:
        return [rf"\cvtopic{{{title}}}", body]
    if layout == "modern":
        return [
            rf"\cventry{{{title}}}{{{latex.inline(entry.dates)}}}{{{_metadata(entry, latex)}}}",
            body,
        ]
    org = ""
    if entry.organization:
        org = (
            r"\quad\textcolor{accent!55!white}{"
            + latex.inline(entry.organization)
            + "}"
        )
    lines = [rf"\cventry{{{title}}}{{{org}}}{{{latex.inline(entry.dates)}}}"]
    if entry.details:
        lines.append(
            " ".join(latex.wrap("tag", latex.inline(d)) for d in entry.details)
            + r"\par\nopagebreak"
        )
    lines.append(body)
    return lines


def _latex_block(lines: list[str], keep: bool) -> list[str]:
    if keep:
        return [r"\begin{cvkeep}", *lines, r"\end{cvkeep}"]
    return lines


def render_latex(
    cv: CV,
    *,
    layout: Layout = "classic",
    theme: Theme | None = None,
    photo: str | Path | None = None,
) -> str:
    """Generate a full document. The optional portrait path is relative to TeX's working directory."""
    language = ""
    if cv.lang.split("-")[0].lower() == "fr":
        language = (
            r"\usepackage[french]{babel}"
            + "\n"
            + r"\frenchsetup{StandardLists=true,AutoSpacePunctuation=false}"
        )
    lines = [
        _layout("tex", layout, theme).replace("@LANGUAGE@", language),
        rf"\newcommand{{\cvname}}{{{tex_escape(cv.name)}}}",
        rf"\hypersetup{{pdftitle={{\cvname}},pdfauthor={{\cvname}},pdflang={{{cv.lang}}}}}",
        r"\begin{document}",
        r"\color{black!90}",
    ]
    if photo is not None:
        photo_type(Path(photo))
        filename = Path(photo).as_posix()
        if not re.fullmatch(r"[a-zA-Z0-9._:/ -]+", filename):
            raise ValueError("Use a simple filename for the TeX portrait")
        lines.append(r"\begin{minipage}[t]{.78\linewidth}\vspace{0pt}")
    lines.append(r"\cvtitle")
    for i, line in enumerate(cv.header):
        if i == 0:
            style = "cvrole"
        elif i == len(cv.header) - 1:
            style = "cvcontact"
        else:
            style = "cvsummary"
        lines.append(rf"\{style}{{{latex.inline(line)}}}")
    if photo is not None:
        lines += [
            r"\end{minipage}\hfill\begin{minipage}[t]{.19\linewidth}\vspace{0pt}\raggedleft",
            rf"\includegraphics[width=\linewidth,height=32mm,keepaspectratio]{{{filename}}}",
            r"\end{minipage}\par",
        ]
    lines.append(r"\cvheaderend")
    for section in cv.sections:
        if section.page_break_before:
            lines.append(r"\newpage")
        content = [
            r"\cvsection{" + latex.inline(section.title) + "}",
            latex.body(section.body, mark_results=layout == "modern"),
        ]
        for index, entry in enumerate(section.entries):
            block = _latex_entry(entry, layout)
            if layout == "modern" and (index > 0 or section.body):
                block.insert(0, r"\cventrysep")
            if index == 0 and _keep_heading(section):
                block = content + block
                content = []
            content.extend(_latex_block(block, entry.keep_together))
        lines.extend(_latex_block(content, section.keep_together))
    lines.append(r"\end{document}")
    return "\n".join(line.rstrip() for line in lines if line) + "\n"


def _print_attributes(anchor: str, keep: bool, new_page: bool = False) -> str:
    if keep:
        classes = "new-page keep-together" if new_page else "keep-together"
        return f' class="{classes}" id="cv-keep-{anchor}"'
    return ' class="new-page"' if new_page else ""


def render_html(
    cv: CV,
    *,
    layout: Layout = "classic",
    theme: Theme | None = None,
    photo: str | Path | None = None,
) -> str:
    """Generate a self-contained HTML preview, with print styles for A4."""
    lines = [
        f'<!doctype html><html lang="{cv.lang}"><head><meta charset="utf-8">',
        f'<meta name="author" content="{escape(cv.name)}">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{escape(cv.name)}</title>",
        "<style>" + _layout("css", layout, theme) + "</style></head><body><header>",
    ]
    if photo is not None:
        path = Path(photo)
        mime = photo_type(path)
        image = path.read_bytes()
        signature = b"\xff\xd8\xff" if mime == "jpeg" else b"\x89PNG\r\n\x1a\n"
        if not image.startswith(signature):
            raise ValueError(f"Invalid {mime.upper()} portrait")
        data = b64encode(image).decode("ascii")
        lines.append(f'<img alt="" src="data:image/{mime};base64,{data}">')
    lines.append(f"<h1>{escape(cv.name)}</h1>")
    lines.extend(f"<div>{html.inline(line)}</div>" for line in cv.header)
    lines.append("</header>")
    for i, section in enumerate(cv.sections):
        placement = _print_attributes(
            str(i), section.keep_together, section.page_break_before
        )
        lines.append(f"<section{placement}>")
        keep_heading = _keep_heading(section)
        if keep_heading:
            placement = _print_attributes(f"{i}-0", keep=True)
            lines.append(f"<div{placement}>")
        lines.append(f"<h2>{html.inline(section.title)}</h2>")
        lines.append(html.body(section.body, mark_results=layout == "modern"))
        for j, entry in enumerate(section.entries):
            with_heading = keep_heading and j == 0
            placement = _print_attributes(
                f"{i}-{j}", entry.keep_together and not with_heading
            )
            lines.append(f"<article{placement}>" + _html_heading(entry, layout))
            lines.append(html.body(entry.body, mark_results=layout == "modern"))
            lines.append("</article>")
            if with_heading:
                lines.append("</div>")
        lines.append("</section>")
    lines.append("</body></html>")
    return "\n".join(lines)


def _html_heading(entry: Entry, layout: Layout) -> str:
    title = html.inline(entry.title)
    if entry.is_topic:
        return f'<h3 class="topic">{title}</h3>'
    dates = (
        f'<span class="dates">{html.inline(entry.dates)}</span>' if entry.dates else ""
    )
    if layout == "modern":
        heading = f"<h3><span>{title}</span>{dates}</h3>"
        if metadata := _metadata(entry, html):
            heading += f'\n<div class="details">{metadata}</div>'
        return heading
    org = (
        f' <span class="org">{html.inline(entry.organization)}</span>'
        if entry.organization
        else ""
    )
    heading = f"<h3>{dates}{title}{org}</h3>"
    if entry.details:
        tags = " ".join(html.wrap("tag", html.inline(d)) for d in entry.details)
        heading += f'\n<div class="details">{tags}</div>'
    return heading
