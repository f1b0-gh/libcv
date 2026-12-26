import base64
import shutil
import subprocess
from pathlib import Path

import pytest

from libcv import CV, load_cv, render_pdf
from libcv.cli import main

ROOT = Path(__file__).resolve().parents[1]
BUNDLE = ROOT / "examples/okf"


@pytest.fixture
def portrait(tmp_path: Path) -> Path:
    # A single RGB pixel keeps the photo tests independent of personal files.
    path = tmp_path / "pixel.png"
    path.write_bytes(
        base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAIAAACQd1Pe"
            "AAAADElEQVR4nGMQNfMCAAD5AJZb7S3sAAAAAElFTkSuQmCC"
        )
    )
    return path


def test_cli_stdout_and_files(tmp_path, capsys, portrait):
    assert main([str(BUNDLE)]) == 0
    assert capsys.readouterr().out.startswith(r"\documentclass")
    for suffix in ("html", "tex"):
        output = tmp_path / "out" / f"cv.{suffix}"
        assert main([str(BUNDLE), "-o", str(output), "--photo", str(portrait)]) == 0
        data = output.read_text()
        assert "Transit Atlas" in data
        assert (
            "data:image/png;base64," if suffix == "html" else "../pixel.png"
        ) in data
    assert not capsys.readouterr().out


def test_pdflatex_passes_are_isolated(monkeypatch, portrait):
    runs = []

    def run(cmd, *, cwd, **kwargs):
        runs.append(cwd)
        assert "-no-shell-escape" in cmd
        assert "-halt-on-error" in cmd
        assert kwargs["timeout"] > 0
        assert (cwd / "portrait.png").read_bytes() == portrait.read_bytes()
        tex = (cwd / "cv.tex").read_text()
        assert r"\includegraphics" in tex and "portrait.png" in tex
        (cwd / "cv.pdf").write_bytes(b"%PDF-" + bytes([len(runs)]))
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(subprocess, "run", run)
    assert render_pdf(CV("Sam"), photo=portrait) == b"%PDF-\x02"
    assert len(runs) == 2 and runs[0] == runs[1]
    assert not runs[0].exists()


@pytest.mark.parametrize(
    "error",
    [
        FileNotFoundError(),
        subprocess.TimeoutExpired("pdflatex", 60),
        subprocess.CalledProcessError(
            1, ["pdflatex"], b"! LaTeX Error: missing package\nPRIVATE"
        ),
    ],
)
def test_failure_cleans_and_preserves_previous_output(
    error, tmp_path, capsys, monkeypatch
):
    runs = []

    def fail(*args, cwd, **kwargs):
        runs.append(cwd)
        raise error

    monkeypatch.setattr(subprocess, "run", fail)
    output = tmp_path / "my.pdf"
    output.write_bytes(b"previous")
    assert main([str(BUNDLE), "-o", str(output)]) == 1
    assert output.read_bytes() == b"previous"
    assert not runs[0].exists()
    diagnostic = capsys.readouterr()
    assert (
        diagnostic.out == ""
        and "pdflatex" in diagnostic.err
        and "PRIVATE" not in diagnostic.err
    )


@pytest.mark.skipif(not shutil.which("pdflatex"), reason="requires TeX Live")
@pytest.mark.parametrize("src", ["examples/okf", "examples/cv-fr.md"])
def test_real_pdflatex(src, portrait):
    assert render_pdf(load_cv(ROOT / src), photo=portrait).startswith(b"%PDF-")


def test_real_weasyprint(tmp_path):
    pytest.importorskip("weasyprint")
    output = tmp_path / "cv.pdf"
    assert main([str(BUNDLE), "-o", str(output), "--engine", "weasyprint"]) == 0
    assert output.read_bytes().startswith(b"%PDF-")
    if shutil.which("pdftotext"):
        text = subprocess.check_output(["pdftotext", str(output), "-"], text=True)
        assert "Camille Laurent" in text
        assert "18%" in text
        assert "Université Grenoble Alpes" in text
