"""Integration with the optional Node reader installed by npm ci."""

import shutil
from pathlib import Path

import pytest

from libcv import load_cv, render_html

ROOT = Path(__file__).resolve().parents[1]
pytestmark = pytest.mark.skipif(
    not shutil.which("node") or not Path("node_modules/@astrokjs/okf").is_dir(),
    reason="install @astrokjs/okf with npm ci to exercise Astrok",
)


def test_same_html_with_astrok():
    bundle = ROOT / "examples/okf"
    assert render_html(load_cv(bundle, reader="astrok")) == render_html(load_cv(bundle))


def test_astrok_selects_only_indexed_content(tmp_path):
    (tmp_path / "index.md").write_text(
        "# CV\n- [Me](me.md)\n- [CV](roles/my%20job.md#details)\n"
    )
    (tmp_path / "me.md").write_text("---\ntype: CV\ntitle: Sam\n---\n")
    (tmp_path / "roles").mkdir()
    (tmp_path / "roles/my job.md").write_text(
        "---\ntype: Entry\ntitle: Engineer\nx-cv-section: Work\n"
        "x-cv-keep-together: false\n---\n#### Details\n\n**Systems**"
    )
    (tmp_path / "draft.md").write_text("---\ntype: Section\ntitle: PRIVATE\n---\nDraft")
    cv = load_cv(tmp_path / "index.md", reader="astrok")
    assert not cv.sections[0].entries[0].keep_together
    doc = render_html(cv)
    assert "<strong>Systems</strong>" in doc
    assert "PRIVATE" not in doc and "x-cv-" not in doc


def test_astrok_reports_missing_links_and_unknown_types(tmp_path):
    (tmp_path / "index.md").write_text(
        "# Test\n- [CV](cv.md)\n- [Job](job.md)\n- [Missing](lost.md)\n"
    )
    (tmp_path / "cv.md").write_text("---\ntype: CV\ntitle: Pat\n---\n")
    (tmp_path / "job.md").write_text("---\ntype: entry\n---\n")
    with pytest.warns(UserWarning) as issues:
        load_cv(tmp_path, reader="astrok")
    assert any("lost.md" in str(issue.message) for issue in issues)
    assert any("job.md" in str(issue.message) for issue in issues)
    with pytest.raises(ValueError, match="lost.md"):
        load_cv(tmp_path, reader="astrok", strict=True)
