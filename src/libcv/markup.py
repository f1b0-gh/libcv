"""Render a shared Markdown subset. Raw HTML and TeX are always text."""

import re
from collections.abc import Callable
from html import escape
from urllib.parse import quote

from markdown_it import MarkdownIt
from markdown_it.tree import SyntaxTreeNode

_md = MarkdownIt("commonmark", {"html": False})

_TEX = str.maketrans(
    {
        "\\": r"\textbackslash{}",
        "{": r"\{",
        "}": r"\}",
        "&": r"\&",
        "#": r"\#",
        "_": r"\_",
        "$": r"\$",
        "%": r"\%",
        "^": r"\textasciicircum{}",
        "~": r"\textasciitilde{}",
        "€": r"\texteuro{}",
        "≥": r"\ensuremath{\geq}",
        "≤": r"\ensuremath{\leq}",
        "·": r"\textperiodcentered{}",
        "\u202f": r"\,",
    }
)


def tex_escape(text: str) -> str:
    return text.translate(_TEX)


def _tex_link(url: str, label: str) -> str:
    target = quote(url, safe=":/?=+&@.,;%#").replace("~", "%7E")
    return rf"\href{{{tex_escape(target)}}}{{{label}}}"


def _is_result(node: SyntaxTreeNode) -> bool:
    """Mark plain bold phrases in lists. Formatted spans keep their own styling."""
    if node.type != "strong" or any(
        child.type not in {"text", "softbreak"} for child in node.children
    ):
        return False
    parent = node.parent
    while parent is not None:
        if parent.type == "list_item":
            return True
        parent = parent.parent
    return False


class Markup:
    def __init__(
        self,
        escape_text: Callable[[str], str],
        link: Callable[[str, str], str],
        wrappers: dict[str, tuple[str, str]],
    ) -> None:
        self.escape = escape_text
        self.link = link
        self.wrappers = wrappers

    def inline(self, text: str) -> str:
        return self._render(SyntaxTreeNode(_md.parseInline(text)))

    def body(self, text: str, *, mark_results: bool = False) -> str:
        return self._render(SyntaxTreeNode(_md.parse(text)), mark_results)

    def wrap(self, kind: str, content: str) -> str:
        start, end = self.wrappers[kind]
        return start + content + end

    def _tags(self, text: str) -> str | None:
        if not text.endswith(" {.tags}"):
            return None
        row = text.removesuffix(" {.tags}")
        label = ""
        if match := re.match(r"(\*\*[^*\n]+:\*\*)\s+", row):
            label, row = self.inline(match[1]) + " ", row[match.end() :]
        # Split only plain text, so dots in links, code and emphasis stay intact.
        inline = SyntaxTreeNode(_md.parseInline(row)).children[0]
        items = [""]
        for child in inline.children:
            if child.type == "text":
                first, *rest = re.split(r"\s+·\s+", child.content)
                items[-1] += self.escape(first)
                items.extend(self.escape(part) for part in rest)
            else:
                items[-1] += self._render(child)
        tags = " ".join(self.wrap("tag", item.strip()) for item in items)
        return self.wrap("paragraph", label + tags)

    def _render(self, node: SyntaxTreeNode, mark_results: bool = False) -> str:
        kind = node.type
        if kind in {"text", "image"}:
            return self.escape(node.content)
        if kind in {"code_inline", "code_block", "fence"}:
            return self.wrap("code", self.escape(node.content))
        if kind == "softbreak":
            return " "
        if kind == "paragraph" and node.parent and node.parent.type == "root":
            tags = self._tags(node.children[0].content)
            if tags is not None:
                return tags
        content = "".join(self._render(child, mark_results) for child in node.children)
        if mark_results and _is_result(node):
            return self.wrap("mark", content)
        if kind == "link":
            url = str(node.attrs["href"])
            if re.match(r"^(https?://|mailto:|tel:)", url, flags=re.IGNORECASE):
                return self.link(url, content)
        if kind in self.wrappers:
            return self.wrap(kind, content)
        return content


latex = Markup(
    tex_escape,
    _tex_link,
    {
        "strong": (r"\textbf{", "}"),
        "mark": (r"\cvmark{", "}"),
        "em": (r"\textit{", "}"),
        "code": (r"\texttt{", "}"),
        "heading": (r"\textbf{", "}\\par\n"),
        "hardbreak": (r"\newline{}", ""),
        "paragraph": ("", "\\par\n"),
        "bullet_list": ("\\begin{itemize}\n", "\\end{itemize}\n"),
        "ordered_list": ("\\begin{enumerate}\n", "\\end{enumerate}\n"),
        "list_item": (r"\item{} ", ""),
        "blockquote": ("\\begin{cvhighlight}\n", "\\end{cvhighlight}\n"),
        "tag": (r"\cvtag{", "}"),
    },
)

html = Markup(
    escape,
    lambda url, label: f'<a href="{escape(url)}">{label}</a>',
    {
        "strong": ("<strong>", "</strong>"),
        "mark": ("<mark>", "</mark>"),
        "em": ("<em>", "</em>"),
        "code": ("<code>", "</code>"),
        "heading": ("<h4>", "</h4>"),
        "hardbreak": ("<br>", ""),
        "paragraph": ("<p>", "</p>\n"),
        "bullet_list": ("<ul>", "</ul>\n"),
        "ordered_list": ("<ol>", "</ol>\n"),
        "list_item": ("<li>", "</li>\n"),
        "blockquote": ("<blockquote>", "</blockquote>\n"),
        "tag": ('<span class="tag">', "</span>"),
    },
)
