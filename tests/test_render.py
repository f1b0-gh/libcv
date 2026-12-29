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
    assert r"\textbf{Compétences clés :}" in tex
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


def test_modern_layout_separates_role_metadata_skills_and_results():
    cv = load_cv(ROOT / "examples/modern-fr.md")
    preview = render_html(cv, layout="modern")
    tex = render_latex(cv, layout="modern")
    assert '<span class="tag">' not in preview
    assert "<strong>Développement</strong>" in preview
    assert '<span class="dates">2023 à aujourd’hui</span></h3>' in preview
    assert '<div class="details">Compagnie d’assurance, Lyon</div>' in preview
    assert (
        r"\cventry{Data Scientist}{2023 à aujourd’hui}{Compagnie d’assurance, Lyon}"
        in tex
    )
    assert "<mark>Temps de recherche d’une clause divisé par 3</mark>" in preview
    assert preview.count("<mark>") == tex.count(r"\cvmark{") == 2
    assert render_html(cv) == render_html(cv, layout="classic")
    assert render_latex(cv) == render_latex(cv, layout="classic")
    assert "<mark>" not in render_html(cv)
    assert r"\textbf{Temps de recherche" in render_latex(cv)


def test_modern_entry_spacing_only_follows_content():
    work = Section(
        "Work",
        entries=(Entry("Analyst", dates="2024"), Entry("Research")),
    )
    study = Section("Study", entries=(Entry("Math", keep_together=False),))
    talks = Section("Talks", "Selected", entries=(Entry("Maps", dates="2025"),))
    cv = CV("Sam", sections=(work, study, talks))
    tex = render_latex(cv, layout="modern").split(r"\begin{document}")[1]
    assert tex.count(r"\cventrysep") == 2
    assert "\\cventrysep\n\\cvtopic{Research}" in tex
    assert "\\cventrysep\n\\cventry{Maps}" in tex
    assert r"\cventrysep" not in render_latex(cv)


def test_modern_layout_escapes_contents_and_keeps_regular_markdown():
    cv = parse_markdown(
        "# Sam\n**Engineer**\n\n## Work\n\nA · B\n\n"
        "C&Q · [Site](https://example.org) {.tags}\n\n"
        "### R&D · A < B\n**2024** | <Paris> · 50 %\n\n"
        "**Intro**\n\n- **<script> & 90 %** and **[link](https://example.org)**"
    )
    theme = Theme("213456", "CAB123")
    preview = render_html(cv, layout="modern", theme=theme)
    tex = render_latex(cv, layout="modern", theme=theme)
    assert "#213456" in preview and "#CAB123" in preview
    assert r"\definecolor{accent}{HTML}{CAB123}" in tex
    assert "<p>A · B</p>" in preview
    assert '<span class="tag">C&amp;Q</span>' in preview
    assert "A &lt; B, &lt;Paris&gt; · 50 %</div>" in preview
    assert '<span class="dates">2024</span>' in preview
    assert (
        "<strong>Engineer</strong>" in preview and "<strong>Intro</strong>" in preview
    )
    assert "<mark>&lt;script&gt; &amp; 90 %</mark>" in preview
    assert '<a href="https://example.org">link</a>' in preview
    assert r"\cvmark{<script> \& 90 \%}" in tex
    assert r"\href{https://example.org}{link}" in tex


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


def test_tags_are_explicit_and_never_split_links_or_code():
    cv = parse_markdown(
        "# Sam\n## Work\n**Note:** I led A · B\n\n"
        "**Tools:** [A · B](https://example.org) · `C · D` {.tags}"
    )
    html = render_html(cv)
    tex = render_latex(cv)
    assert "<strong>Note:</strong> I led A · B" in html
    assert html.count('<span class="tag">') == tex.count(r"\cvtag{") == 2
    assert '<a href="https://example.org">A · B</a>' in html
    assert "<code>C · D</code>" in html
    assert r"\href{https://example.org}{A \textperiodcentered{} B}" in tex


def test_language_metadata_and_accent():
    cv = parse_markdown("---\nlang: fr-CA\n---\n# Léo & Camille\n## Expertise\n≥ 100")
    html = render_html(cv, theme=Theme(accent="000000"))
    assert '<html lang="fr-CA">' in html
    assert '<meta name="author" content="Léo &amp; Camille">' in html
    assert ".org { color: #737373;" in html
    tex = render_latex(cv)
    assert r"\usepackage[french]{babel}" in tex
    assert r"pdflang={fr-CA}" in tex
    assert r"\ensuremath{\geq}" in tex
    with pytest.raises(ValueError, match="language"):
        CV("Sam", lang='en" onclick="oops')
