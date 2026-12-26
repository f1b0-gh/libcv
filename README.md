# libcv

When you add a job to your CV, the title, dates and achievements should all
appear in the next PDF. libcv reads the entire CV from Markdown and generates
a fresh LaTeX document or HTML page. You can also keep each role in a separate
file and choose which ones to include by editing a Markdown index.

The [fictional example](examples/okf/index.md) lists two jobs. Move the
Library Lab link above Transit Atlas and those jobs change places in the
Experience section. Remove a link to leave that job out of this CV while
keeping its source file.

## Try it

From the checkout, use [uv](https://docs.astral.sh/uv/) with CPython 3.12
or newer. These commands create the output directory and replace the named
outputs after a successful render. Both work without a TeX installation.

```sh
uv run --locked libcv examples/okf -o build/camille.html
uv run --locked libcv examples/okf -o build/camille.tex
```

Open the HTML file in a browser to see the profile, both roles, a highlighted
project and education. To make a PDF, choose an engine.

```sh
# Compile the LaTeX layout with pdflatex on PATH
uv run --locked libcv examples/okf -o build/camille.pdf

# Print the HTML layout with WeasyPrint
uv run --locked --extra weasyprint libcv examples/okf --engine weasyprint -o build/camille.pdf
```

- **pdfLaTeX** runs twice in a temporary directory to resolve the page count.
  Use TeX Live with the recommended fonts and LaTeX extra packages.
  [layout.tex](src/libcv/layout.tex) lists the packages it loads. The default
  fonts target Latin scripts.
- **WeasyPrint** needs its [system libraries](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html).
  Font availability and page breaks can differ between the two engines.

Pass `--photo portrait.jpg` to include a JPEG or PNG. PDF builds stage or
embed the portrait and HTML embeds it. For a saved TeX file, the CLI writes a
relative image path. Compile from the output directory and keep the photo in
place. Use a simple filename without TeX punctuation. Omit `-o` to send
LaTeX to stdout. Use `--primary 15364A --accent B66A22` to change the colors.

## Use it in Python

Add the checkout to another project with `uv add /path/to/libcv`. From this
checkout you can try the following in `uv run --locked python`.

```python
from libcv import Theme, load_cv, render_latex

cv = load_cv("examples/okf")
assert [role.organization for role in cv.sections[1].entries] == [
    "Transit Atlas",
    "Library Lab",
]
tex = render_latex(cv, theme=Theme(primary="15364A", accent="B66A22"))
assert r"\cvsection{Experience}" in tex
```

`load_cv(path)` and `parse_markdown(text)` return the same immutable
[CV, Section and Entry records](src/libcv/model.py). You can construct them
directly or use `dataclasses.replace` to customize a copy. `render_latex`
and `render_html` return strings. `render_pdf(cv, engine="pdflatex")` returns
bytes. Invalid CV data raises `ValueError`, filesystem errors raise
`OSError`, and compiler errors raise `libcv.BuildError`.

## Write one Markdown file

```md
# Camille Laurent
**Information designer**
Lyon · [Email](mailto:camille@example.org)

## Profile

I design maps and signs for public spaces.

**Skills:** Cartography · Python · QGIS

## Experience

### Designer · Library Lab
**2018 – 2022** | Grenoble · Public libraries

- Tested shelf labels with readers in **nine branches**.

> **Workshops**
> - Taught mapmaking with open data.
```

Use a plain name after `#`. Each nonempty line before the first `##` becomes
a header line. Section names and order are yours. Use `###` for jobs,
degrees or other entries. The organization after ` · ` is optional. A bold
line directly under an entry heading supplies its dates, with optional
details after `|`. Leave a blank line after the heading if the body starts
with a bold paragraph. An entry without dates, organization or details gets
a simple subheading. Keep a blank line before a horizontal rule so Markdown
treats it as a separator.

Body text supports paragraphs, lists, blockquotes, emphasis, inline code and
links to HTTP(S), email and phone destinations. A paragraph starting with a
bold label ending in a colon and containing items separated by ` · ` becomes
a row of tags. Raw HTML and LaTeX are treated as text. Inline images render
as their alt text. Tables, footnotes and arbitrary Markdown extensions have
no special layout.

Try the [fictional French CV](examples/cv-fr.md) as a single Markdown file.

```sh
uv run --locked libcv examples/cv-fr.md -o build/camille-fr.tex
```

## Organize reusable files with OKF

[Open Knowledge Format v0.3](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md)
uses Markdown files with YAML frontmatter. The following types and
`x-cv-*` fields are conventions defined by libcv.

| Type | Content |
| --- | --- |
| [CV](examples/okf/camille.md) | Exactly one selected document. Its `title` or leading `#` gives the name. The body follows the single-file format. Its own sections come first. |
| [Section](examples/okf/education.md) | The title names a section. Write paragraphs, lists and optional `###` entries in the body. Set `x-cv-page-break-before: true` for a new page in LaTeX and print. |
| [Entry](examples/okf/work/transit.md) | The title names one role or degree. Set `x-cv-section` to group entries by section name in first-seen order. Optional fields are `x-cv-organization`, `x-cv-dates` and `x-cv-details` (a list of strings). |

Use strings for metadata values, quoting single years such as `"2024"`.
Section and Entry titles default to the filename stem. Documents with the
same section name share one heading, with the section text above its entries.
The reader ignores unknown document types and extra metadata.

Pass the directory or its root `index.md`. When the index exists, only direct
local Markdown links from that index select documents. Relative and
bundle-root paths work. Repeated links count once. Missing targets, external
URLs, hidden paths, symlinks, reserved files and untyped notes are skipped.
Without an index, **all** recognized documents in the directory tree are
eligible, in sorted path order. Keep a root index when you have draft jobs
that should stay out of the PDF.

## Render HTML with Astrok

The optional [Astrok](https://github.com/f1b0-gh/astrok/tree/v0.2.0-beta.1)
reader uses `@astrokjs/okf/site` to load a local bundle and resolve its index
links. It passes the selected documents to the same CV layout used by the
Python reader. This keeps dates, tags and print breaks consistent. The
standalone HTML works offline without client-side JavaScript.

Use Node.js 24 or 26 and run these commands from the project root.

```sh
npm ci --omit=optional
uv run --locked libcv examples/okf --reader astrok -o build/camille.html
```

In another npm project install `@astrokjs/okf@0.2.0-beta.1` there and call
`load_cv("path/to/bundle", reader="astrok")` from that directory. Astrok
validates the whole bundle in memory, including unlisted files. Only selected
CV content goes into the output. No raw Markdown, search index or site
directory is written. For a single Markdown file use the default reader.

## Check the package

```sh
uv lock --check
uv run --locked ruff format --check src tests
uv run --locked ruff check .
uv run --locked ty check
uv run --locked pytest
uv build
```

The [build tests](tests/test_build.py) run live pdfLaTeX checks when
`pdflatex` is installed. Use `uv run --locked --extra weasyprint pytest`
to include the HTML-to-PDF test. With `pdftotext` installed it also checks
the text extracted from the resulting PDF.
