# libcv

libcv turns a Markdown CV into a **PDF**, a **standalone HTML page** or a
**LaTeX file**. You can use it from the command line or Python.

Write your CV in [one file](examples/cv-fr.md), or keep each job in a
separate file and [choose which jobs to include](examples/okf/index.md)
for each application.

## Build the example

From the repository root, build a PDF with [Nix flakes](docs/reference.md#nix-setup).
The first run downloads the tools, including TeX Live.

```sh
nix run . -- examples/okf -o build/camille.pdf
```

For an HTML preview, you only need [uv](https://docs.astral.sh/uv/) and
Python 3.12 or newer.

```sh
uv run --locked libcv examples/okf -o build/camille.html
```

Open either file. Under **Experience**, Camille's job at Transit Atlas
appears first. Move Library Lab above it in [index.md](examples/okf/index.md)
and rerun the command to reverse the order.

## Choose a layout

The default `classic` layout uses colored job headings. For a quieter page
with outlined skills and highlighted results, try [the modern layout](docs/modern-fr.png).

```sh
uv run --locked libcv examples/modern-fr.md --layout modern -o build/modern-fr.html
nix run . -- examples/modern-fr.md --layout modern -o build/modern-fr.pdf
```

In [Camille Martin’s CV](examples/modern-fr.md), each line ending in
`{.tags}` groups skills into a row. Bold phrases in bullets pick out
results, such as the drop in search time. You can [switch layouts](docs/reference.md#layouts)
without editing the CV.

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
- `nix flake check` runs the tests with both PDF engines and the Astrok reader.

See the [reference](docs/reference.md) for Markdown syntax, Astrok,
the Python API and [checks with uv](docs/reference.md#development).

## License

libcv is licensed under the [Apache License, Version 2.0](LICENSE).
