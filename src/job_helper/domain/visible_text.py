"""Texto visible de un documento HTML, línea a línea y con su elemento."""

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser

_VOID_TAGS = frozenset(
    {
        "area",
        "base",
        "br",
        "col",
        "embed",
        "hr",
        "img",
        "input",
        "link",
        "meta",
        "param",
        "source",
        "track",
        "wbr",
    }
)
_IGNORED_TAGS = frozenset({"script", "style", "noscript"})
_DISPLAY_NONE = re.compile(r"display\s*:\s*none", re.IGNORECASE)


@dataclass(eq=False, slots=True)
class VisibleElement:
    """Elemento visible del documento, con su padre y sus atributos."""

    tag: str
    attributes: dict[str, str]
    parent: "VisibleElement | None" = None

    def is_within(self, ancestor: "VisibleElement") -> bool:
        """Indica si el elemento es `ancestor` o está dentro de él."""
        current: VisibleElement | None = self
        while current is not None:
            if current is ancestor:
                return True
            current = current.parent
        return False


@dataclass(frozen=True, slots=True)
class VisibleLine:
    """Línea de texto visible y el elemento que la contiene."""

    text: str
    element: VisibleElement


@dataclass(frozen=True, slots=True)
class VisibleText:
    """Líneas visibles y elementos visibles, en el orden del documento."""

    lines: tuple[VisibleLine, ...] = ()
    elements: tuple[VisibleElement, ...] = ()


def _is_hidden(tag: str, attributes: dict[str, str]) -> bool:
    if tag in _IGNORED_TAGS:
        return True
    if "hidden" in attributes:
        return True
    if attributes.get("aria-hidden", "").strip().lower() not in ("", "false"):
        return True
    if "aria-hidden" in attributes and attributes["aria-hidden"].strip() == "":
        return True
    if _DISPLAY_NONE.search(attributes.get("style", "")):
        return True
    return tag == "input" and attributes.get("type", "").strip().lower() == "hidden"


@dataclass(slots=True)
class _Builder(HTMLParser):
    lines: list[VisibleLine] = field(default_factory=list)
    elements: list[VisibleElement] = field(default_factory=list)
    _stack: list[VisibleElement] = field(default_factory=list)
    _hidden: list[bool] = field(default_factory=list)

    def __post_init__(self) -> None:
        HTMLParser.__init__(self, convert_charrefs=True)

    def handle_starttag(self, tag, attrs):
        attributes = {name: value or "" for name, value in attrs}
        parent = self._stack[-1] if self._stack else None
        hidden = (self._hidden[-1] if self._hidden else False) or _is_hidden(
            tag, attributes
        )
        if tag in _VOID_TAGS:
            if not hidden:
                self.elements.append(VisibleElement(tag, attributes, parent))
            return
        element = VisibleElement(tag, attributes, parent)
        self._stack.append(element)
        self._hidden.append(hidden)
        if not hidden:
            self.elements.append(element)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in _VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self._stack) - 1, -1, -1):
            if self._stack[index].tag == tag:
                del self._stack[index:]
                del self._hidden[index:]
                return

    def handle_data(self, data):
        if not self._stack or self._hidden[-1]:
            return
        text = " ".join(data.split())
        if text:
            self.lines.append(VisibleLine(text, self._stack[-1]))


def visible_text(html: str) -> VisibleText:
    """Devuelve las líneas y los elementos visibles del HTML, en orden.

    Ignora `script`, `style`, `noscript`, los elementos con `aria-hidden`,
    `hidden` o `display:none` y los `input` de tipo `hidden`, con todo lo
    que contienen. Cada nodo de texto no vacío es una línea con los espacios
    colapsados.
    """
    builder = _Builder()
    builder.feed(html)
    builder.close()
    return VisibleText(tuple(builder.lines), tuple(builder.elements))
