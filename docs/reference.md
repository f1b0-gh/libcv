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
  LaTeX extra packages. [layout.tex](../src/libcv/layout.tex) lists the
  packages. The default fonts target Latin scripts.
- **WeasyPrint** uses the [HTML layout](../src/libcv/layout.css) and needs
  [native libraries](https://doc.courtbouillon.org/weasyprint/stable/first_steps.html).
  Fonts and page breaks can differ from pdfLaTeX.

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
- Use `**Skills:** Cartography · Python · QGIS` for tags and a blockquote
  for a highlighted project. Leave a blank line before a horizontal rule.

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
skips missing files, external links, hidden paths, symlinks, reserved files
and untyped notes. Without an index it scans the directory tree and includes
all recognized documents in sorted path order.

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

## Python API

`load_cv(path)` and `parse_markdown(text)` return an immutable
[CV](../src/libcv/model.py) with sections and entries. You can construct
these records directly or use `dataclasses.replace` to customize a copy.

`render_html(cv)` and `render_latex(cv)` return strings.
`render_pdf(cv, engine="pdflatex")` returns bytes. All three accept a
`theme` such as `Theme(primary="15364A", accent="B66A22")`.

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
