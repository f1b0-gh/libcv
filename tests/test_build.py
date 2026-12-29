import base64
import shutil
import subprocess
from pathlib import Path

import pytest

from libcv import CV, load_cv, parse_markdown, render_pdf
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


def test_modern_cli_layout_and_color_override(tmp_path, capsys):
    output = tmp_path / "cv.html"
    assert (
        main(
            [str(BUNDLE), "--layout", "modern", "--accent", "AB6543", "-o", str(output)]
        )
        == 0
    )
    html = output.read_text()
    assert "Download PDF" not in html
    assert "#AB6543" in html and "#20252B" in html
    assert "<mark>34 routes</mark>" in html
    assert "Transit Atlas, Lyon · Team of 4</div>" in html
    assert '<span class="dates">2022 – present</span>' in html
    assert main([str(BUNDLE), "--layout", "modern"]) == 0
    assert r"\cvmark{34 routes}" in capsys.readouterr().out
    with pytest.raises(SystemExit) as exc:
        main([str(BUNDLE), "--layout", "unknown"])
    assert exc.value.code == 2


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


def test_pdflatex_unicode_error_suggests_weasyprint(tmp_path, capsys, monkeypatch):
    def fail(*args, **kwargs):
        log = "! LaTeX Error: Unicode character П (U+041F)\nPRIVATE"
        raise subprocess.CalledProcessError(1, ["pdflatex"], log.encode())

    monkeypatch.setattr(subprocess, "run", fail)
    assert main([str(BUNDLE), "-o", str(tmp_path / "cv.pdf")]) == 1
    message = capsys.readouterr().err
    assert "U+041F" in message and "--engine weasyprint" in message
    assert "PRIVATE" not in message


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


@pytest.fixture(params=["pdflatex", "weasyprint"])
def printed_pages(request):
    if not shutil.which("pdftotext"):
        pytest.skip("requires pdftotext")
    if request.param == "pdflatex":
        if not shutil.which("pdflatex"):
            pytest.skip("requires TeX Live")
    else:
        pytest.importorskip("weasyprint")

    def pages(markdown: str, *, layout="classic") -> list[str]:
        pdf = render_pdf(parse_markdown(markdown), engine=request.param, layout=layout)
        text = subprocess.check_output(["pdftotext", "-", "-"], input=pdf).decode()
        return text.rstrip("\f").split("\f")

    return pages


def test_modern_example_fits_and_results_are_searchable(printed_pages):
    markdown = (ROOT / "examples/modern-fr.md").read_text(encoding="utf-8")
    (page,) = printed_pages(markdown, layout="modern")
    text = " ".join(page.split())
    assert text.count("Camille Martin") == 1
    assert "évaluation de LLM" in text
    assert "Compagnie d’assurance, Lyon" in text
    assert (
        "82 % des demandes orientées sans intervention, contre 55 % auparavant" in text
    )
    assert "200 questions de test rejouées à chaque version" in text
    assert "Anglais" in text
    assert "{.tags}" not in text


def test_job_moves_with_heading_and_highlight(printed_pages):
    first, second = printed_pages(
        "# Sam\n## Profile\n"
        + "- Earlier task\n" * 36
        + "\n## Experience\n### Designer · Studio\n**2024** | Paris\n\n"
        + "- Designed maps\n" * 24
        + "\n> Final highlight"
    )
    assert "Earlier task" in first
    for label in ("Experience", "Designer", "Paris", "Final highlight"):
        assert label in second and label not in first
    assert second.count("Designed maps") == 24


def test_job_can_use_remaining_space_when_breaks_allowed(printed_pages):
    first, second = printed_pages(
        "# Sam\n## Profile\n"
        + "- Earlier task\n" * 36
        + "\n## Experience\n### Designer · Studio {.allow-breaks}\n**2024** | Paris\n\n"
        + "- Designed maps\n" * 24
        + "\n> Final highlight"
    )
    assert "Designer" in first and "Final highlight" in second
    assert "Designed maps" in first and "Designed maps" in second


def test_keep_section_moves_multiple_jobs(printed_pages):
    first, second = printed_pages(
        "# Sam\n## Profile\n"
        + "- Earlier task\n" * 36
        + "\n## Experience {.keep-together}\n### Designer · Studio\n**2024** | Paris\n\n"
        + "- Designed maps\n" * 9
        + "\n> First highlight\n\n### Engineer · Lab\n**2023** | Lyon\n\n"
        + "- Built tools\n" * 9
        + "\n> Second highlight"
    )
    assert "Earlier task" in first
    for label in (
        "Experience",
        "Designer",
        "First highlight",
        "Engineer",
        "Second highlight",
    ):
        assert label in second and label not in first


def test_oversized_section_can_break_between_jobs(printed_pages):
    first, second = printed_pages(
        "# Sam\n## Experience {.keep-together}\n### Designer · Studio\n\n"
        + "- Designed maps\n" * 32
        + "\n### Engineer · Lab\n\n"
        + "- Built tools\n" * 32
    )
    assert "Experience" in first and first.count("Designed maps") == 32
    assert "Engineer" in second and second.count("Built tools") == 32


def test_oversized_job_can_span_pages(printed_pages):
    pages = printed_pages(
        "# Sam\n## Experience {.keep-together}\n### Developer · Studio\n\n"
        + "- Built tools\n" * 115
        + "\n> Final highlight"
    )
    assert len(pages) > 1
    assert "Developer" in pages[0] and "Final highlight" in pages[-1]
    assert all("Built tools" in page for page in pages)
    assert sum(page.count("Built tools") for page in pages) == 115


@pytest.mark.parametrize("content", [None, "---\ntpye: Entry\n---\n# Analyst"])
def test_cli_strict_failure_keeps_previous_file(tmp_path, capsys, content):
    (tmp_path / "index.md").write_text("# CV\n- [CV](cv.md)\n- [Lost](lost.md)")
    (tmp_path / "cv.md").write_text("---\ntype: CV\ntitle: Lee\n---")
    if content is not None:
        (tmp_path / "lost.md").write_text(content)
    output = tmp_path / "cv.html"
    output.write_text("original")
    args = [str(tmp_path), "-o", str(output)]
    assert main([*args, "--strict"]) == 1
    assert output.read_text() == "original"
    assert "lost.md" in capsys.readouterr().err
    assert main(args) == 0
    assert "lost.md" in capsys.readouterr().err
    assert "<h1>Lee</h1>" in output.read_text()


def test_output_permissions_and_failed_replace(tmp_path, monkeypatch):
    reference = tmp_path / "control"
    reference.write_text("control")
    output = tmp_path / "cv.html"
    args = [str(BUNDLE), "-o", str(output)]
    assert main(args) == 0
    assert output.stat().st_mode == reference.stat().st_mode
    output.chmod(0o640)
    assert main(args) == 0
    assert output.stat().st_mode & 0o777 == 0o640
    output.write_text("previous")

    def fail(*args):
        raise OSError("replacement blocked")

    monkeypatch.setattr("libcv.cli.os.replace", fail)
    assert main(args) == 1
    assert output.read_text() == "previous"
    assert set(tmp_path.iterdir()) == {reference, output}


def test_modern_long_title_no_date_and_page_count(printed_pages):
    pages = printed_pages(
        "# Sam\n## Work\n### Senior information designer for metropolitan transit networks "
        "and accessible regional wayfinding · Studio\n**2020 – present** | Paris\n\n"
        "- Designed maps\n\n### Consultant · Lab\n\n- Built tools\n\n"
        "## Projects\n" + "- More details\n" * 50,
        layout="modern",
    )
    assert len(pages) == 2
    first, second = pages
    for phrase in (
        "Senior",
        "wayfinding",
        "2020",
        "present",
        "Paris",
        "Consultant",
        "Lab",
    ):
        assert phrase in first
    assert "1/2" in "".join(first.split())
    assert "2/2" in "".join(second.split())
