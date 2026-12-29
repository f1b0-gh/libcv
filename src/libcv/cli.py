"""Command-line entry point for libcv."""

import argparse
import os
import stat
import sys
import warnings
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory

from .model import LAYOUTS, Theme
from .pdf import BuildError, render_pdf
from .render import render_html, render_latex
from .source import load_cv


def _write(output: Path, data: bytes) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    # A private directory keeps the staging file inaccessible until replacement.
    # Creating it normally lets the OS apply the caller's umask to new outputs.
    with TemporaryDirectory(dir=output.parent) as directory:
        staged = Path(directory) / "output"
        staged.write_bytes(data)
        try:
            mode = output.lstat().st_mode
        except FileNotFoundError:
            pass
        else:
            if stat.S_ISREG(mode):
                staged.chmod(mode & 0o777)
        os.replace(staged, output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Build a CV from Markdown or an OKF directory."
    )
    parser.add_argument("source", type=Path, help="Markdown file or OKF bundle")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        help="destination .tex, .html or .pdf (default: LaTeX on stdout)",
    )
    parser.add_argument("--photo", type=Path, help="JPEG or PNG portrait")
    parser.add_argument("--lang", help="document language, e.g. en or fr-CA")
    parser.add_argument(
        "--strict", action="store_true", help="fail on OKF reader warnings"
    )
    parser.add_argument(
        "--reader",
        choices=("python", "astrok"),
        default="python",
        help="OKF bundle reader (default: python)",
    )
    parser.add_argument(
        "--engine",
        choices=("pdflatex", "weasyprint"),
        help="PDF engine (default: pdflatex)",
    )
    parser.add_argument(
        "--layout",
        choices=LAYOUTS,
        default="classic",
        help="CV layout (default: classic)",
    )
    parser.add_argument("--primary", help="primary RGB hex, e.g. 3D2B5C")
    parser.add_argument("--accent", help="accent RGB hex, e.g. C99A2A")
    args = parser.parse_args(argv)
    output = args.output
    suffix = output.suffix.lower() if output else ".tex"
    if suffix not in (".pdf", ".html", ".tex"):
        parser.error("Use an output filename ending in .pdf, .html or .tex")
    if args.engine and suffix != ".pdf":
        parser.error("--engine requires PDF output")
    try:
        defaults = LAYOUTS[args.layout]
        theme = Theme(
            args.primary if args.primary is not None else defaults.primary,
            args.accent if args.accent is not None else defaults.accent,
        )
        with warnings.catch_warnings(record=True) as issues:
            cv = load_cv(args.source, reader=args.reader, strict=args.strict)
        for issue in issues:
            print(f"libcv: warning: {issue.message}", file=sys.stderr)
        if args.lang is not None:
            cv = replace(cv, lang=args.lang)
        photo = args.photo
        if photo and not photo.is_file():
            raise ValueError(f"Portrait not found: {photo}")
        if suffix == ".pdf":
            data = render_pdf(
                cv,
                layout=args.layout,
                theme=theme,
                photo=photo,
                engine=args.engine or "pdflatex",
            )
        elif suffix == ".html":
            data = render_html(cv, layout=args.layout, theme=theme, photo=photo).encode(
                "utf-8"
            )
        else:
            if photo:
                photo = os.path.relpath(photo, output.parent if output else Path.cwd())
            tex = render_latex(cv, layout=args.layout, theme=theme, photo=photo)
            if not output:
                sys.stdout.write(tex)
                return 0
            data = tex.encode("utf-8")
        _write(output, data)
    except (ValueError, OSError, BuildError) as exc:
        print(f"libcv: {exc}", file=sys.stderr)
        return 1
    return 0
