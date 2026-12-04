"""Texto visible: elementos ocultos, espacios colapsados y orden."""

from pathlib import Path

import pytest

from job_helper.domain.visible_text import visible_text

FIXTURES = Path(__file__).parent.parent / "fixtures"


def _texts(html: str) -> list[str]:
    return [line.text for line in visible_text(html).lines]


def test_fixture_keeps_only_visible_text_in_order() -> None:
    html = (FIXTURES / "hidden_text.html").read_text(encoding="utf-8")

    assert _texts(html) == ["Visible uno", "Visible dos con espacios"]


@pytest.mark.parametrize(
    "hidden",
    [
        "<script>oculto</script>",
        "<style>oculto</style>",
        "<noscript>oculto</noscript>",
        '<div aria-hidden="true">oculto</div>',
        "<div hidden>oculto</div>",
        '<div style="display:none">oculto</div>',
        '<div style="color:red; DISPLAY : NONE">oculto</div>',
    ],
)
def test_hidden_element_text_is_ignored(hidden: str) -> None:
    assert _texts(f"<body><p>visible</p>{hidden}</body>") == ["visible"]


def test_hidden_input_is_not_a_visible_element() -> None:
    result = visible_text(
        '<body><input type="hidden" name="x"><input type="text"></body>'
    )

    inputs = [el for el in result.elements if el.tag == "input"]
    assert [el.attributes["type"] for el in inputs] == ["text"]


def test_hidden_element_hides_its_descendants() -> None:
    html = (
        '<div aria-hidden="true"><a href="/jobs/view/1">oculto</a></div><p>visible</p>'
    )
    result = visible_text(html)

    assert [line.text for line in result.lines] == ["visible"]
    assert all(el.tag != "a" for el in result.elements)


def test_aria_hidden_false_stays_visible() -> None:
    assert _texts('<div aria-hidden="false">visible</div>') == ["visible"]


def test_each_text_node_is_a_line_with_collapsed_spaces() -> None:
    assert _texts("<div> uno   dos <span>tres\n cuatro</span></div>") == [
        "uno dos",
        "tres cuatro",
    ]


def test_line_points_to_its_element() -> None:
    result = visible_text('<div><a href="/x">enlace</a></div>')

    line = result.lines[0]
    assert line.element.tag == "a"
    assert line.element.parent is not None
    assert line.element.parent.tag == "div"
    assert line.element.is_within(line.element.parent)
    assert not line.element.parent.is_within(line.element)


def test_empty_document_has_no_lines() -> None:
    result = visible_text("")

    assert result.lines == ()
    assert result.elements == ()
