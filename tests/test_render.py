from pathlib import Path

import pytest

from libcv import (
    CV,
    Entry,
    Section,
    Theme,
    load_cv,
    parse_markdown,
    render_html,
    render_latex,
)

ROOT = Path(__file__).resolve().parents[1]


def test_french_document():
    cv = load_cv(ROOT / "examples/cv-fr.md")
    tex = render_latex(cv)
    assert tex.count(r"\cventry{") == 7
    assert tex.count(r"\begin{cvhighlight}") == 3
    assert tex.partition(r"\cventry{")[0].count(r"\cvtag{") == 6
    assert r"18 \%" in tex
    assert r"Recherche \& design" in tex
    assert "Université Grenoble Alpes" in tex
    assert "Automatisation des contrôles avec Python" in tex
    assert r"\includegraphics" not in tex
    assert r"\pageref*{LastPage}" in tex
    assert tex == render_latex(cv)


def test_escape_every_field_and_render_nested_inline():
    attack = r"\input{file} & $ # _ ^ ~ %"
    entry = Entry(
        attack,
        attack,
        attack,
        (attack,),
        "- *first **second***\n- [Site](https://example.org/a_b?q=1&x=2#f)",
    )
    cv = CV(attack, (attack,), (Section(attack, entries=(entry,)),))
    tex = render_latex(cv)
    assert r"\input" not in tex
    assert (
        tex.count(
            r"\textbackslash{}input\{file\} \& \$ \# \_ \textasciicircum{} \textasciitilde{} \%"
        )
        >= 7
    )
    assert r"\textit{first \textbf{second}}" in tex
    assert r"\href{" in tex and "Site" in tex


def test_html_and_tex_do_not_load_embedded_markdown_assets():
    cv = parse_markdown(
        "# Lee\n\n## Work\n<script>no</script> ![photo](http://remote/image.png)\n\n[bad](file:///etc/hosts)"
    )
    html = render_html(cv)
    assert "<script>" not in html
    assert "<img" not in html
    assert 'href="file:' not in html
    assert r"\includegraphics" not in render_latex(cv)


def test_programmatic_document_and_theme():
    cv = CV("Alex", sections=(Section("Talks", "- **Maps** at *North*"),))
    theme = Theme(primary="aa0011")
    assert r"\definecolor{primary}{HTML}{aa0011}" in render_latex(cv, theme=theme)
    assert "<strong>Maps</strong> at <em>North</em>" in render_html(cv, theme=theme)
    with pytest.raises(ValueError):
        Theme(primary="white}")


def test_explicit_page_break_and_undated_subheading():
    second = Section(
        "Hobbies", entries=(Entry("Music", body="Piano"),), page_break_before=True
    )
    cv = CV("Alex", sections=(Section("Languages", "English"), second))
    tex = render_latex(cv)
    assert "\\newpage\n\\begin{cvkeep}\n\\cvsection{Hobbies}" in tex
    assert r"\cvtopic{Music}" in tex
    preview = render_html(cv)
    assert '<section class="new-page">' in preview
    assert "<h2>Hobbies</h2>" in preview
    assert '<h3 class="topic">Music</h3>' in preview


def test_placement_wraps_only_selected_blocks():
    work = Section(
        "Experience",
        entries=(Entry("Designer"), Entry("Developer", keep_together=False)),
        page_break_before=True,
        keep_together=True,
    )
    cv = CV("Sam", sections=(work,))
    html = render_html(cv)
    assert '<section class="new-page keep-together"' in html
    assert html.count('<div class="keep-together"') == 1
    assert "</article>\n</div>\n<article>" in html
    assert '<article><h3 class="topic">Developer' in html
    tex = render_latex(cv)
    assert tex.count(r"\begin{cvkeep}") == tex.count(r"\end{cvkeep}") == 2
    assert "\\newpage\n\\begin{cvkeep}" in tex
    assert "\\end{cvkeep}\n\\cvtopic{Developer}\n\\end{cvkeep}" in tex
