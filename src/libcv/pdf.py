"""PDF compilation without writing intermediates next to the source."""

import shutil
import subprocess
from collections import Counter
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from .model import CV, Layout, Theme
from .render import photo_type, render_html, render_latex


class BuildError(RuntimeError):
    """The selected PDF engine is unavailable or failed to compile the CV."""


def _compile(directory: Path) -> bytes:
    command = [
        "pdflatex",
        "-no-shell-escape",
        "-interaction=nonstopmode",
        "-halt-on-error",
        "cv.tex",
    ]
    try:
        # The second pass resolves the total page count in the footer.
        for _ in range(2):
            subprocess.run(
                command,
                cwd=directory,
                check=True,
                timeout=60,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
            )
    except FileNotFoundError as exc:
        raise BuildError(
            "pdflatex was not found. Install TeX Live or use --engine weasyprint."
        ) from exc
    except subprocess.TimeoutExpired as exc:
        raise BuildError("pdflatex timed out after 60 seconds") from exc
    except subprocess.CalledProcessError as exc:
        log = (exc.stdout or b"").decode("utf-8", errors="replace")
        message = next(
            (line for line in log.splitlines() if line.startswith("! ")),
            "inspect the .tex output",
        )
        if message.startswith("! LaTeX Error: Unicode character"):
            message += (
                ". Try --engine weasyprint with a font that supports this character."
            )
        raise BuildError(f"pdflatex failed: {message}") from exc
    output = directory / "cv.pdf"
    if not output.is_file():
        raise BuildError("pdflatex produced no PDF")
    return output.read_bytes()


def render_pdf(
    cv: CV,
    *,
    layout: Layout = "classic",
    theme: Theme | None = None,
    photo: str | Path | None = None,
    engine: Literal["pdflatex", "weasyprint"] = "pdflatex",
) -> bytes:
    """Return a compiled PDF. The optional WeasyPrint engine uses the HTML layout."""
    if engine == "weasyprint":
        try:
            weasyprint = import_module("weasyprint")
        except ImportError as exc:
            raise BuildError("Install libcv[weasyprint] to use this engine") from exc
        except OSError as exc:
            raise BuildError("Check the WeasyPrint system libraries") from exc
        source = weasyprint.HTML(
            string=render_html(cv, layout=layout, theme=theme, photo=photo)
        )
        document = source.render()
        # An oversized block can leave a page with only its heading. WeasyPrint
        # repeats its anchor on each fragment, so relax only those keeps once.
        counts = Counter(
            name
            for page in document.pages
            for name in page.anchors
            if name.startswith("cv-keep-")
        )
        split = [f"#{name}" for name, count in counts.items() if count > 1]
        # A browser can't test the total page count in a page selector.
        # Restore the first footer here only for multi-page PDFs.
        if len(document.pages) > 1:
            css = (
                "@page :first { @bottom-center { content: var(--footer) !important; } }"
            )
            if split:
                css += ", ".join(split) + " { break-inside: auto !important; }"
            return source.write_pdf(stylesheets=[weasyprint.CSS(string=css)])
        return document.write_pdf()
    if engine != "pdflatex":
        raise ValueError(f"Unknown PDF engine: {engine}")
    with TemporaryDirectory(prefix="libcv-") as work:
        directory = Path(work)
        staged = None
        if photo is not None:
            path = Path(photo)
            photo_type(path)
            staged = "portrait" + path.suffix.lower()
            shutil.copyfile(path, directory / staged)
        tex = render_latex(cv, layout=layout, photo=staged, theme=theme)
        (directory / "cv.tex").write_text(tex, encoding="utf-8")
        return _compile(directory)
