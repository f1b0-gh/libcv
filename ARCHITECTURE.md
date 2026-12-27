# How libcv renders a CV

Both readers turn the source into the same immutable Python records.
The PDF engines then use the same LaTeX or HTML that libcv can export
on its own. The arrows show how the data moves.

```mermaid
flowchart TD
    accTitle: From CV source to printable documents
    accDescr: Python reads Markdown or an OKF folder. The optional Astrok reader sends OKF documents to Python as JSON. Both paths produce a CV that renders to LaTeX or HTML. Either output can become a PDF.
    File["Markdown file"] -->|Text| Source["source.py"]
    Bundle["OKF folder"] -->|Default reader| Source
    Bundle -->|Optional reader| Node["Astrok in Node.js"]
    Node -->|JSON on stdout| Source
    Source -->|CV with sections and entries| Render["render.py"]
    Render --> TeX["LaTeX source"]
    Render --> HTML["Standalone HTML"]
    TeX -->|pdfLaTeX subprocess| PDF["PDF bytes"]
    HTML -->|WeasyPrint in Python| PDF
```

## Follow one job

Run `nix run . -- examples/okf -o build/camille.pdf` from the checkout.
The [CLI](src/libcv/cli.py) passes the input path to `load_cv` and uses
the output suffix to select the renderer. Python callers can start at any
of the [public functions or records](src/libcv/__init__.py).

1. **Select the documents.** [The index](examples/okf/index.md) links
   [Transit Atlas](examples/okf/work/transit.md) before Library Lab.
   The [Python reader](src/libcv/source.py) follows local links in that
   order. With `--reader astrok`, [the adapter](src/libcv/astrok.py)
   runs [a Node.js script](src/libcv/astrok.mjs) that loads the bundle
   and returns selected documents and warnings over standard output.
2. **Assemble the CV.** Both bundle readers feed paths, metadata and
   Markdown bodies to `_assemble`. It requires one `CV` document and groups
   entries by section title. The two jobs share one Experience section.
   A single Markdown file takes a shorter path through `parse_markdown`,
   where `##` and `###` supply the same section and entry structure.
3. **Render the content.** The [model](src/libcv/model.py) keeps the job's
   title, organization, dates and details separate from its Markdown body.
   [The renderers](src/libcv/render.py) lay out the heading and pass the
   body to [the shared Markdown renderer](src/libcv/markup.py). The night
   service quotation becomes a `cvhighlight` frame in TeX or a
   `blockquote` in HTML. Raw HTML and TeX in the body are escaped.

[Source tests](tests/test_sources.py) cover selection, ordering and invalid
metadata. [Astrok tests](tests/test_astrok.py) compare the HTML from both
readers. [Renderer tests](tests/test_render.py) cover escaping and layout.

## Where page breaks happen

The model stores [placement preferences](docs/reference.md#pagination).
Only the layout engine knows how tall the job is in the chosen font.
A section can request a fresh page independently of whether it should
stay together. When sections merge, a request from any contributor applies
to the combined section.

- **LaTeX.** [The template](src/libcv/layout.tex) measures a `cvkeep`
  block in a vertical box. When a section starts directly with an entry,
  the first measurement includes its section heading. A box that fits
  within the printable height moves as a unit. Taller blocks are typeset
  again in normal flow, so a long section can still keep individual jobs
  together.
- **HTML.** [Print CSS](src/libcv/layout.css) requests `break-inside: avoid`
  for selected blocks. Browsers apply it when printing. For PDF,
  [the WeasyPrint path](src/libcv/pdf.py) checks the generated block IDs
  on each page. An ID on multiple pages identifies a block that split
  despite the request. One more layout pass allows breaks in those blocks
  so oversized content can use the space beneath its heading.

## Output and failure handling

[PDF compilation](src/libcv/pdf.py) returns bytes. The default engine stages
TeX and an optional portrait in a temporary directory, then runs pdfLaTeX
twice to resolve the footer's page count. The directory is removed on success
or failure. The optional WeasyPrint path uses the HTML string in memory.

For file output, the CLI finishes rendering before writing a temporary
file beside the destination and calling `os.replace`. A compiler failure
leaves the previous file intact. [Build tests](tests/test_build.py)
exercise that failure and use `pdftotext` to check which page contains
each job in real PDFs. See [development checks](docs/reference.md#development)
for the tools needed to run them.
