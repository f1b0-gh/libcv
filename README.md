# libcv

libcv turns a Markdown CV into a **PDF**, a **standalone HTML page** or a
**LaTeX file**. You can use it from the command line or Python.

Write your CV in [one file](examples/cv-fr.md), or keep each job in a
separate file and [choose which jobs to include](examples/okf/index.md)
for each application.

[View the Astrok demo](https://f1b0-gh.github.io/libcv/) · [Download the PDF](https://f1b0-gh.github.io/libcv/cv.pdf)

## Preview a CV

With [uv](https://docs.astral.sh/uv/), Git and a [Markdown CV](#write-your-own-cv)
saved as `cv.md`, build an HTML preview without cloning the repository.

```sh
uvx --from git+https://github.com/f1b0-gh/libcv.git libcv cv.md --layout modern -o cv.html
```

## Build the example

From the repository root, use uv for HTML or [Nix flakes](docs/reference.md#nix-setup)
for PDF. The first Nix run downloads TeX Live.

```sh
uv run --locked libcv examples/okf -o build/camille.html
nix run . -- examples/okf -o build/camille.pdf
```

Open either file. Under **Experience**, Camille's job at Transit Atlas
appears first. Move Library Lab above it in [index.md](examples/okf/index.md)
and rerun the command to reverse the order.

## Choose a layout

The default `classic` layout uses colored job headings. The [modern layout](docs/modern-fr.png)
aligns dates on the right and highlights results in the job description.

```sh
uv run --locked libcv examples/modern-fr.md --layout modern -o build/modern-fr.html
nix run . -- examples/modern-fr.md --layout modern -o build/modern-fr.pdf
```

In [Camille Martin’s CV](examples/modern-fr.md), skills are grouped by field.
One bold phrase per job draws attention to a result, such as the drop in
search time. You can [switch layouts](docs/reference.md#layouts) without
editing the CV.

## Write your own CV

Save this as `cv.md`. Use `#` for your name, `##` for sections and `###` for
individual jobs, projects or degrees.

```md
# Camille Laurent
Information designer · Lyon

## Experience

### Lead information designer · Transit Atlas
**2022 – present** | Lyon · Team of 4

- Redesigned the bus map for **34 routes**.
```

```sh
nix run . -- cv.md -o build/cv.pdf
```

The output extension selects the format. Use `.pdf`, `.html` or `.tex`.
libcv creates the output directory and replaces the file after a successful
render. See [output options](docs/reference.md#output) for photos, colors
and PDF engines.

For a CV split across files, the [OKF guide](docs/reference.md#multiple-files)
explains how to group entries and keep drafts out of the result.

When printing, libcv keeps each `###` job with its dates, bullets and
highlights if they fit on a page. To keep several jobs together, write
`## Experience {.keep-together}`. See [pagination](docs/reference.md#pagination)
for long entries and OKF files.

## Use it in Python

Run `uv run --locked python` from the checkout, or add the library to
another project with `uv add /path/to/libcv`.

```python
from pathlib import Path

from libcv import load_cv, render_html

cv = load_cv("cv.md")
Path("cv.html").write_text(render_html(cv), encoding="utf-8")
```

## Development

[Architecture](ARCHITECTURE.md) traces a job from Markdown to both PDF engines.

- `nix develop` provides Python, uv, Node.js 24 and the PDF tools.
- `nix build` creates `./result/bin/libcv`.
- `nix build .#demo` turns [the OKF example](examples/okf) into
  `result/index.html` and `result/cv.pdf` with Astrok and the modern layout.
- `nix flake check` builds the demo and tests both PDF engines and readers.

See the [reference](docs/reference.md) for Markdown syntax, Astrok,
the Python API and [checks with uv](docs/reference.md#development).

## License

libcv is licensed under the [Apache License, Version 2.0](LICENSE).
