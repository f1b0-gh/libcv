"""Pure text rendering, apart from packaged layouts and an optional portrait."""

import re
from base64 import b64encode
from html import escape
from importlib.resources import files
from pathlib import Path

from .markup import html, latex, tex_escape
from .model import CV, DEFAULT_THEME, Entry, Section, Theme


def _layout(filename: str, theme: Theme) -> str:
    template = files("libcv").joinpath(filename).read_text(encoding="utf-8")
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


def _latex_entry(entry: Entry) -> list[str]:
    if entry.is_topic:
        return [r"\cvtopic{" + latex.inline(entry.title) + "}", latex.body(entry.body)]
    org = ""
    if entry.organization:
        org = (
            r"\quad\textcolor{accent!55!white}{"
            + latex.inline(entry.organization)
            + "}"
        )
    lines = [
        rf"\cventry{{{latex.inline(entry.title)}}}{{{org}}}{{{latex.inline(entry.dates)}}}"
    ]
    if entry.details:
        lines.append(
            " ".join(latex.wrap("tag", latex.inline(d)) for d in entry.details)
            + r"\par\nopagebreak"
        )
    lines.append(latex.body(entry.body))
    return lines


def _latex_block(lines: list[str], keep: bool) -> list[str]:
    if keep:
        return [r"\begin{cvkeep}", *lines, r"\end{cvkeep}"]
    return lines


def render_latex(
    cv: CV, *, theme: Theme = DEFAULT_THEME, photo: str | Path | None = None
) -> str:
    """Generate a full document. The optional portrait path is relative to TeX's working directory."""
    lines = [
        _layout("layout.tex", theme),
        rf"\newcommand{{\cvname}}{{{tex_escape(cv.name)}}}",
        r"\begin{document}",
        r"\color{black!90}",
    ]
    if photo is not None:
        photo_type(Path(photo))
        filename = Path(photo).as_posix()
        if not re.fullmatch(r"[a-zA-Z0-9._:/ -]+", filename):
            raise ValueError("Use a simple filename for the TeX portrait")
        lines.append(r"\begin{minipage}[t]{.78\linewidth}\vspace{0pt}")
    lines.append(r"{\fontsize{26}{30}\selectfont\bfseries\color{primary}\cvname\par}")
    for line in cv.header:
        lines.append(r"{\small\color{black!75}" + latex.inline(line) + r"\par}")
    if photo is not None:
        lines += [
            r"\end{minipage}\hfill\begin{minipage}[t]{.19\linewidth}\vspace{0pt}\raggedleft",
            rf"\includegraphics[width=\linewidth,height=32mm,keepaspectratio]{{{filename}}}",
            r"\end{minipage}\par",
        ]
    lines.append(r"\textcolor{accent}{\rule{\linewidth}{.8pt}}\par")
    for section in cv.sections:
        if section.page_break_before:
            lines.append(r"\newpage")
        content = [
            r"\cvsection{" + latex.inline(section.title) + "}",
            latex.body(section.body),
        ]
        for index, entry in enumerate(section.entries):
            block = _latex_entry(entry)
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
    cv: CV, *, theme: Theme = DEFAULT_THEME, photo: str | Path | None = None
) -> str:
    """Generate a self-contained HTML preview, with print styles for A4."""
    lines = [
        '<!doctype html><html><head><meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        f"<title>{escape(cv.name)}</title>",
        "<style>" + _layout("layout.css", theme) + "</style></head><body><header>",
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
        lines.append(html.body(section.body))
        for j, entry in enumerate(section.entries):
            dates = (
                f'<span class="dates">{html.inline(entry.dates)}</span>'
                if entry.dates
                else ""
            )
            org = (
                f' <span class="org">{html.inline(entry.organization)}</span>'
                if entry.organization
                else ""
            )
            kind = ' class="topic"' if entry.is_topic else ""
            with_heading = keep_heading and j == 0
            placement = _print_attributes(
                f"{i}-{j}", entry.keep_together and not with_heading
            )
            lines.append(
                f"<article{placement}><h3{kind}>{dates}{html.inline(entry.title)}{org}</h3>"
            )
            if entry.details:
                lines.append(
                    '<div class="details">'
                    + " ".join(html.wrap("tag", html.inline(d)) for d in entry.details)
                    + "</div>"
                )
            lines.append(html.body(entry.body))
            lines.append("</article>")
            if with_heading:
                lines.append("</div>")
        lines.append("</section>")
    lines.append("</body></html>")
    return "\n".join(lines)
