"""PDF compilation without writing intermediates next to the source."""

import shutil
import subprocess
from importlib import import_module
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from .model import CV, DEFAULT_THEME, Theme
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
        raise BuildError(f"pdflatex failed: {message}") from exc
    output = directory / "cv.pdf"
    if not output.is_file():
        raise BuildError("pdflatex produced no PDF")
    return output.read_bytes()


def render_pdf(
    cv: CV,
    *,
    theme: Theme = DEFAULT_THEME,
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
        return weasyprint.HTML(
            string=render_html(cv, theme=theme, photo=photo)
        ).write_pdf()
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
        tex = render_latex(cv, photo=staged, theme=theme)
        (directory / "cv.tex").write_text(tex, encoding="utf-8")
        return _compile(directory)
