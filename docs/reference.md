# libcv reference

[Build the example](../README.md#build-the-example) from the repository root.

## Nix setup

If flakes are disabled, enable them for a single command with
`--extra-experimental-features` immediately after `nix`.

```sh
nix --extra-experimental-features 'nix-command flakes' run . -- examples/okf -o build/camille.pdf
```

`nix run`, `nix build` and `nix flake check` use the Python packages from
Nixpkgs pinned in [flake.lock](../flake.lock). Inside `nix develop`, the uv
commands use [uv.lock](../uv.lock). Entering the shell leaves dependency
installation to uv and npm.

## Output

| Output | How to select it |
| --- | --- |
| Standalone HTML | `-o cv.html` |
| LaTeX source | `-o cv.tex`, or omit `-o` for standard output |
| PDF from LaTeX | `-o cv.pdf` |
| PDF from HTML | `--engine weasyprint -o cv.pdf` |

The Nix package includes both PDF engines. With uv, choose one of these
commands.

```sh
uv run --locked libcv examples/okf -o build/camille.pdf
uv run --locked --extra weasyprint libcv examples/okf --engine weasyprint -o build/camille.pdf
```

- **pdfLaTeX** runs twice in a temporary directory to resolve the page count.
  Outside the Nix shell, install TeX Live with the recommended fonts and
  LaTeX extra packages. For French, include Babel French and French
  hyphenation patterns. The default fonts target Latin scripts. For other
  scripts use WeasyPrint with fonts that cover the characters you need.
- **WeasyPrint** uses the [HTML layout](../src/libcv/layout.css) and needs
  [native libraries](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html).
  Fonts and page breaks can differ from pdfLaTeX.

Set `lang: fr` in the Markdown or OKF CV frontmatter, or use `--lang fr`
to override it. The language defaults to `en`. HTML uses the language tag,
and pdfLaTeX loads French hyphenation for `fr` and regional tags like `fr-CA`.
Both engines use the name for the PDF title and author. One-page PDFs
omit the footer. Browser printing omits it on the first page.

New files follow the process umask. Replacing a regular file preserves
its read, write and execute permissions.

## Layouts

Use `--layout modern` with Markdown or OKF for HTML, LaTeX or either PDF
engine. Compare the [French example](../examples/modern-fr.md) with its
[pdfLaTeX output](modern-fr.png). Omit the option or use `--layout classic`
for the original compact layout.

```md
# Camille Martin
AI Engineer
Python, PyTorch, LangChain · 5 ans d’expérience
Lyon · [camille@example.org](mailto:camille@example.org)

## Compétences

**IA** — PyTorch, LangChain, RAG, agents

## Expériences

### Data Scientist · Compagnie d’assurance
**2023 à aujourd’hui** | Lyon

- Création d’un assistant de recherche. **Temps de recherche divisé par 3**.
```

- In `modern`, the first line below the name is the role. A final line
  after the role uses smaller type for contact details. Lines in between
  form the summary.
- End a standalone paragraph with ` {.tags}` to turn its middle-dot-separated
  items into tags in either layout. Separate groups with a blank line.
  Each group wraps as needed. Keep individual tags short for LaTeX.
- In `modern`, dates appear at the right of the job title or below it
  on narrow screens. The organization and details appear underneath.
- In lists, `modern` gives plain `**bold phrases**` a pale accent background
  that wraps with the text. Bold spans containing links, code or other
  formatting keep their usual styling. The `classic` layout keeps bold type.

Use `--primary 15364A --accent B66A22` to change the colors. Add a JPEG or
PNG with `--photo portrait.jpg`. HTML and PDF include the image. Saved TeX
refers to it by relative path, so keep the photo in place and compile from
the output directory. Choose a filename without TeX punctuation.

## Single file

See the [Markdown example](../README.md#write-your-own-cv) and the
[complete French CV](../examples/cv-fr.md).

- Start with `# Name`. Each nonempty line before the first `##` becomes a
  header line. Choose your own section names and order.
- In `### Designer · Library Lab`, the organization after ` · ` is optional.
  Put `**2018 – 2022** | Grenoble` directly below it for dates and details.
  Leave a blank line if the body starts with a bold paragraph instead.
  An entry with just a title and body gets a simple subheading.
- Use `**Skills:** Cartography · Python · QGIS {.tags}` for tags. The
  `{.tags}` suffix is now required even on labelled lines. A dot inside
  a link or code span stays in the same tag. Use a blockquote for a
  highlighted project. Leave a blank line before a horizontal rule.

Paragraphs, lists, emphasis, code and HTTP(S), email and phone links work in
both layouts. Raw HTML and LaTeX appear as text. Inline images show their
alt text. Tables and footnotes have no special layout.

## Pagination

Each `###` entry stays together by default. If a job fits on a fresh page
but the current page has too little space, its heading, dates, details,
bullets and highlights move together. Sections can break between jobs.

To keep a short **section** on one page, add `{.keep-together}` at the end
of its heading. This also works for a section containing only text or a list.

```md
## Experience {.keep-together}

### Designer · Transit Atlas
**2022 – present**

- Redesigned the bus map.

### Designer · Library Lab
**2018 – 2022**

- Tested shelf labels with readers.
```

If the whole section is too tall, each job still has its own setting.
An entry taller than a page can split. To let a shorter job use the
space left on a page, write `### Designer · Library Lab {.allow-breaks}`.
Leave the section free to split as well. This also helps when a browser
moves an oversized entry to a fresh page before splitting it.

| Scope | OKF frontmatter | Python | Default |
| --- | --- | --- | --- |
| Section, including all grouped entries | `x-cv-keep-together: true` | `Section(..., keep_together=True)` | Allow breaks |
| Individual entry | `x-cv-keep-together: false` | `Entry(..., keep_together=False)` | Keep together |

Use unquoted `true` or `false` in OKF. To keep the two jobs in the
[example bundle](../examples/okf/index.md) together, add a file with
the following frontmatter and link it from the index alongside the jobs.

```yaml
---
type: Section
title: Experience
x-cv-keep-together: true
---
```

To always start a section on a fresh page, set `x-cv-page-break-before: true`
on the section. You can combine it with `x-cv-keep-together`. These settings
apply to PDF and printed HTML. The screen preview scrolls continuously.
Fonts and available space can change where each engine breaks a page.

## Multiple files

The [example folder](../examples/okf) uses
[Open Knowledge Format v0.3](https://github.com/open-knowledge-format/open-knowledge-format/blob/main/SPEC.md).
Pass the folder or its root `index.md` to libcv. Each Markdown file starts
with a YAML block. The following types and `x-cv-*` fields belong to libcv.

| Type | What to put in the file |
| --- | --- |
| [CV](../examples/okf/camille.md) | Select exactly one. Give the name in `title` or a leading `#`. Any sections in this file come first. |
| [Section](../examples/okf/education.md) | Use the section name as the title. Add text and optional `###` entries. Set `x-cv-page-break-before: true` to start a new printed page. |
| [Entry](../examples/okf/work/transit.md) | Give the role or degree as the title and set `x-cv-section`. Optional fields include `x-cv-organization`, `x-cv-dates` and `x-cv-details` (a list of strings). |

Quote single years such as `"2024"` to keep them as strings. Section and
Entry titles default to the filename stem. Matching section names share
one heading, in order of first appearance, with section text above the entries.

**Keep a root index to exclude drafts.** The Python reader selects direct
local Markdown links from [index.md](../examples/okf/index.md) in order,
counting each target once. It accepts relative and bundle-root paths and
skips external links, hidden paths, symlinks and reserved files. It warns if
a linked document has no `type`. Without an index it scans the directory tree
in sorted path order and silently skips untyped notes.

Missing local Markdown files, unknown document types and unsupported
`x-cv-*` fields produce warnings. To stop before writing a partial CV,
use `--strict` or `load_cv(path, strict=True)`. This also makes warnings
from the optional Astrok reader fatal.

### Optional Astrok reader

Use Node.js 24 or 26 from the repository root. `nix develop` supplies Node.js 24.

```sh
npm ci --omit=optional
uv run --locked libcv examples/okf --reader astrok -o build/camille.html
```

[Astrok](https://github.com/f1b0-gh/astrok/tree/v0.2.0-beta.1) validates
the whole folder in memory, including unlisted files. Only selected content
appears in the CV. In another npm project, install `@astrokjs/okf@0.2.0-beta.1`
there and call `load_cv("path/to/bundle", reader="astrok")` from that
directory. Use the default Python reader for a single file.

### GitHub Pages demo

`nix build .#demo` builds the [live demo](https://f1b0-gh.github.io/libcv/)
using Astrok with strict checks and the modern layout.
The output contains only `index.html` and `cv.pdf` for [the public bundle](../examples/okf).
The download link appears only in the demo's screen view.
CI checks the demo on pull requests and pushes to `main`. To publish,
choose GitHub Actions as the Pages source, then run the CI workflow manually
on `main`. The workflow uploads only these two files.

## Python API

`load_cv(path)` and `parse_markdown(text)` return an immutable
[CV](../src/libcv/model.py) with sections and entries. You can construct
these records directly or use `dataclasses.replace` to customize a copy.

`render_html(cv)` and `render_latex(cv)` return strings.
`render_pdf(cv, engine="pdflatex")` returns bytes. All three accept
`layout="classic"` (default) or `layout="modern"`. To override the layout's
colors, pass a `theme` such as `Theme(primary="15364A", accent="B66A22")`.

```python
from libcv import load_cv, render_html

cv = load_cv("examples/modern-fr.md")
preview = render_html(cv, layout="modern")
```

Invalid data raises `ValueError`, filesystem errors raise `OSError` and
PDF compilation failures raise `libcv.BuildError`.

## Development

```sh
uv lock --check
uv run --locked ruff format --check src tests
uv run --locked ruff check .
uv run --locked ty check
uv run --locked pytest
uv build
```

The [PDF tests](../tests/test_build.py) use `pdflatex` and `pdftotext`
when available. Run `uv run --locked --extra weasyprint pytest` to include
WeasyPrint. Install the [Astrok reader](#optional-astrok-reader) to run
the Node.js tests too.
