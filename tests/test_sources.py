from pathlib import Path

import pytest

from libcv import CV, Entry, Section, load_cv, parse_markdown

ROOT = Path(__file__).resolve().parents[1]


def test_french_markdown():
    source = ROOT / "examples/cv-fr.md"
    original = source.read_bytes()
    cv = load_cv(source)
    profile, work, school, training = cv.sections
    assert cv.name == "Camille Laurent"
    assert cv.lang == "fr"
    assert len(cv.header) == 4
    assert "Compétences clés" in profile.body
    assert len(work.entries) == 5
    assert work.entries[0].organization == "Transit Atlas"
    assert work.entries[0].dates == "2022 – aujourd’hui"
    assert len(work.entries[2].details) == 3
    assert sum("> **" in entry.body for entry in work.entries) == 3
    assert len(school.entries) == 2
    assert training.body.count("- ") == 6
    assert source.read_bytes() == original


def test_markdown_is_independent_of_language_and_section_names():
    cv = parse_markdown(
        "# Ada\n**Field engineer**\nParis\n\n## Projets\n\nIntro\n\n"
        "### Role · Studio\n**2020–21** | Lead · Remote\n\n- One\n> Two\n\n---\n"
    )
    entry = Entry("Role", "Studio", "2020–21", ("Lead", "Remote"), "- One\n> Two")
    assert cv == CV(
        "Ada", ("**Field engineer**", "Paris"), (Section("Projets", "Intro", (entry,)),)
    )


def test_okf_example_order_and_entry_metadata():
    cv = load_cv(ROOT / "examples/okf")
    assert cv.name == "Camille Laurent"
    assert [s.title for s in cv.sections] == ["Profile", "Experience", "Education"]
    transit, library = cv.sections[1].entries
    assert transit.organization == "Transit Atlas"
    assert transit.details == ("Lyon", "Team of 4")
    assert library.dates == "2018 – 2022"
    assert cv.sections[2].entries[0].dates == "2016 – 2018"


@pytest.mark.parametrize(
    "text", ["", "## No name", "# A\n# B", "# A\n### No section", "# A\n## "]
)
def test_bad_structure(text):
    with pytest.raises(ValueError):
        parse_markdown(text)


def test_yaml_errors_do_not_echo_records():
    for text in (
        "---\ntype: CV",
        "---\n- text\n---",
        "---\ntitle: [PRIVATE\n---",
        "---\ntitle: false\n---",
    ):
        with pytest.raises(ValueError) as error:
            parse_markdown(text)
        assert "PRIVATE" not in str(error.value)


def test_index_is_a_selection_of_local_concepts(tmp_path):
    root = tmp_path / "cv"
    root.mkdir()
    (root / "work").mkdir()
    (root / "me.md").write_text("---\ntype: CV\ntitle: No\nunknown: 4\n---\n")
    (root / "work" / "new job.md").write_text(
        "---\ntype: Section\n---\n# Projects\n\nA report"
    )
    (root / "old.md").write_text("---\ntype: Section\ntitle: Past\n---\nResearch")
    (root / "notes.md").write_text("---\ntype: Other\n---\nNot part of the CV")
    (root / "readme.md").write_text("# Instructions")
    for path in (
        root / "unlisted.md",
        root / "log.md",
        root / ".private.md",
        tmp_path / "outside.md",
    ):
        path.write_text("---\ntype: CV\ntitle: Private\n---\n")
    (root / "outside.md").symlink_to(tmp_path / "outside.md")
    (root / "loop.md").symlink_to(root / "loop.md")
    index = root / "index.md"
    index.write_text(
        '---\nokf_version: "0.9"\n---\n# Bundle\n'
        "- [Me](me.md)\n- [New](/work/new%20job.md#summary)\n"
        "- [Past][past]\n- [Again](old.md)\n- [Reserved](log.md)\n"
        "- [Other](notes.md)\n- [Untyped](readme.md)\n- [Bad](a%00.md)\n"
        "- [Hidden](.private.md)\n- [External](https://example.org/outside.md)\n"
        "- [Traversal](%2e%2e/outside.md)\n- [Symlink](outside.md)\n"
        "- [Cycle](loop.md)\n- [Missing](missing.md)\n\n[past]: ./old.md\n"
    )
    with pytest.warns(UserWarning) as issues:
        cv = load_cv(index)
    assert len(issues) == 3
    assert any("readme.md: missing type" in str(issue.message) for issue in issues)
    assert cv == CV(
        "No", sections=(Section("Projects", "A report"), Section("Past", "Research"))
    )


@pytest.mark.parametrize("job", ["# Analyst", "---\ntpye: Entry\n---\n# Analyst"])
def test_untyped_document_only_warns_when_selected(tmp_path, job):
    (tmp_path / "cv.md").write_text("---\ntype: CV\ntitle: Pat\n---\n")
    (tmp_path / "job.md").write_text(job)
    assert load_cv(tmp_path, strict=True) == CV("Pat")
    index = tmp_path / "index.md"
    index.write_text("- [CV](cv.md)\n- [Job](job.md)")
    with pytest.warns(UserWarning, match=r"job\.md: missing type"):
        assert load_cv(index) == CV("Pat")
    with pytest.raises(ValueError, match=r"job\.md: missing type"):
        load_cv(tmp_path, strict=True)


def test_no_index_uses_sorted_paths_and_ignores_reserved_and_hidden(tmp_path):
    (tmp_path / "cv.md").write_text("---\ntype: CV\n---\n# Pat")
    (tmp_path / "b.md").write_text("---\ntype: Section\ntitle: B\n---\n")
    (tmp_path / "a.md").write_text("---\ntype: Section\ntitle: A\n---\n")
    (tmp_path / "log.md").write_text("---\ntype: CV\ntitle: Not a concept\n---\n")
    (tmp_path / ".drafts").mkdir()
    (tmp_path / ".drafts/cv.md").write_text("---\ntype: CV\ntitle: Private\n---\n")
    assert load_cv(tmp_path) == CV("Pat", sections=(Section("A"), Section("B")))


@pytest.mark.parametrize(
    "extra",
    [
        "x-cv-section: []",
        "x-cv-section: 0",
        "x-cv-dates: 2020",
        "x-cv-dates: null",
        "x-cv-details: string",
        "x-cv-details: [false]",
        "x-cv-details: [null]",
        "x-cv-keep-together: null",
        'x-cv-keep-together: "false"',
    ],
)
def test_bad_entry_has_file_context(tmp_path, extra):
    (tmp_path / "cv.md").write_text("---\ntype: CV\ntitle: Alex\n---\n")
    group = "" if "x-cv-section" in extra else "x-cv-section: Work\n"
    (tmp_path / "job.md").write_text(f"---\ntype: Entry\n{group}{extra}\n---\n")
    with pytest.raises(ValueError, match="job.md"):
        load_cv(tmp_path)


def test_bundle_needs_one_cv(tmp_path):
    with pytest.raises(ValueError, match="type: CV"):
        load_cv(tmp_path)
    for name in ("one", "two"):
        (tmp_path / f"{name}.md").write_text(f"---\ntype: CV\ntitle: {name}\n---\n")
    with pytest.raises(ValueError, match="exactly one"):
        load_cv(tmp_path)


def test_items_extend_sections_defined_in_the_cv(tmp_path):
    (tmp_path / "cv.md").write_text(
        "---\ntype: CV\ntitle: Pat\n---\n## Work\n\nRecent roles"
    )
    (tmp_path / "job.md").write_text(
        "---\ntype: Entry\nx-cv-section: Work\ntitle: Maker\n---\n"
    )
    assert load_cv(tmp_path).sections == (
        Section("Work", "Recent roles", (Entry("Maker"),)),
    )


def test_missing_explicit_index_does_not_select_every_file(tmp_path):
    (tmp_path / "draft.md").write_text("---\ntype: CV\ntitle: Pat\n---\n")
    with pytest.raises(FileNotFoundError):
        load_cv(tmp_path / "index.md")


def test_bold_paragraph_after_blank_line_is_not_a_date():
    cv = parse_markdown(
        "# Alex\n## Skills\n### Teaching\n\n**Associate since 2007**\n\nWorkshops"
        "\n\n### Diploma\n**2022**\n\nApplied mathematics"
    )
    teaching, diploma = cv.sections[0].entries
    assert teaching.dates == ""
    assert teaching.body == "**Associate since 2007**\n\nWorkshops"
    assert diploma.dates == "2022"


@pytest.mark.parametrize("flag", ["true", "false", "0", "null", '"false"'])
def test_placement_is_an_explicit_boolean(tmp_path, flag):
    (tmp_path / "cv.md").write_text("---\ntype: CV\ntitle: Alex\n---\n## Work")
    (tmp_path / "school.md").write_text(
        f"---\ntype: Section\ntitle: Education\nx-cv-page-break-before: {flag}\n---\n"
    )
    if flag in ("true", "false"):
        assert load_cv(tmp_path).sections[1].page_break_before is (flag == "true")
    else:
        with pytest.raises(ValueError, match="x-cv-page-break-before"):
            load_cv(tmp_path)


def test_heading_placement_preserves_dates_and_unrelated_text():
    cv = parse_markdown(
        "# Sam\n## Work {.keep-together}\n### Designer · Studio {.allow-breaks}\n"
        "**2024** | Paris\n\n- Maps\n### Engineer\n\nPlain {.allow-breaks}\n"
        "## Skills {.other}\n### Teaching {.allow-breaks}\n\nWorkshops"
    )
    work, skills = cv.sections
    assert work.title == "Work" and work.keep_together
    assert work.entries == (
        Entry("Designer", "Studio", "2024", ("Paris",), "- Maps", keep_together=False),
        Entry("Engineer", body="Plain {.allow-breaks}"),
    )
    assert skills.title == "Skills {.other}" and not skills.keep_together
    assert not skills.entries[0].keep_together


def test_bundle_combines_section_placement_and_preserves_entry_override(tmp_path):
    (tmp_path / "cv.md").write_text("---\ntype: CV\ntitle: Sam\n---\n## Work")
    (tmp_path / "job.md").write_text(
        "---\ntype: Entry\ntitle: Designer\nx-cv-section: Work\n"
        "x-cv-keep-together: false\n---\n"
    )
    section = tmp_path / "work.md"
    meta = "---\ntype: Section\ntitle: Work\nx-cv-page-break-before: true\n"
    section.write_text(meta + "x-cv-keep-together: true\n---\n")
    assert load_cv(tmp_path).sections == (
        Section(
            "Work",
            entries=(Entry("Designer", keep_together=False),),
            page_break_before=True,
            keep_together=True,
        ),
    )
    section.write_text(meta + "x-cv-keep-together: 1\n---\n")
    with pytest.raises(ValueError, match="work.md: x-cv-keep-together"):
        load_cv(tmp_path)


@pytest.mark.parametrize("separator", ["\u2028", "\u2029", "\f", "\v", "\r", "\r\n"])
def test_line_separators_preserve_heading_offsets(separator):
    markdown = "# Lee\nRole\nLyon\n## Work\n### Designer\n**2021**\n\n- Maps"
    assert parse_markdown(
        markdown.replace("Role\n", "Role" + separator)
    ) == parse_markdown(markdown)


def test_bom_in_text_files_and_bundle_index(tmp_path):
    text = "\ufeff# Sam\n## Work"
    assert parse_markdown(text).name == "Sam"
    cv = tmp_path / "cv.md"
    cv.write_text("\ufeff---\ntitle: Sam\ntype: CV\n---\n## Work")
    assert load_cv(cv) == parse_markdown(text)
    (tmp_path / "index.md").write_text("\ufeff---\ntitle: CV\n---\n[CV](cv.md)")
    assert load_cv(tmp_path) == parse_markdown(text)


def test_yaml_errors_include_original_line_without_input():
    with pytest.raises(ValueError, match="line 3") as error:
        parse_markdown("---\ntitle: Lee\nprivate: ]SECRET\n---\n")
    assert "SECRET" not in str(error.value)


def test_bundle_warns_for_dropped_content_and_strict_rejects_it(tmp_path):
    (tmp_path / "index.md").write_text(
        "# Test\n- [Me](me.md)\n- [Missing](lost.md)\n- [Bad](job.md)\n- [Work](work.md)"
    )
    (tmp_path / "me.md").write_text("---\ntype: CV\ntitle: Lee\n---\n")
    (tmp_path / "job.md").write_text("---\ntype: entry\n---\n")
    (tmp_path / "work.md").write_text(
        "---\ntype: Entry\nx-cv-section: Work\nx-cv-date: '2021'\nx-cv-page-break-before: true\n---\n"
    )
    with pytest.warns(UserWarning) as issues:
        cv = load_cv(tmp_path)
    assert cv.sections[0].entries[0].title == "work"
    messages = [str(w.message) for w in issues]
    assert len(messages) == 4
    for target in ("lost.md", "job.md", "x-cv-date", "x-cv-page-break-before"):
        assert any(target in message for message in messages)
    with pytest.raises(ValueError, match="lost.md"):
        load_cv(tmp_path, strict=True)
    (tmp_path / "lost.md").write_text("---\ntype: Section\n---\n")
    with pytest.raises(ValueError, match="job.md"):
        load_cv(tmp_path, strict=True)
    (tmp_path / "job.md").write_text("---\ntype: Section\n---\n")
    with pytest.raises(ValueError, match="work.md.*x-cv-date"):
        load_cv(tmp_path, strict=True)
