"""Tarjetas: enlaces, tarjeta anidada, texto oculto, duplicados y orden."""

from pathlib import Path

import pytest

from job_helper.domain.job_cards import extract_cards
from job_helper.domain.modality import Modality

FIXTURES = Path(__file__).parent.parent / "fixtures"
CANONICAL = "https://www.linkedin.com/jobs/view/{}"


def _fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def _card(
    link: str, title: str = "Titulo", rest: str = "<p>Acme</p><p>Madrid</p>"
) -> str:
    return f'<div><a href="{link}">{title}</a>{rest}</div>'


def test_fixture_extracts_cards_in_document_order() -> None:
    cards = extract_cards(_fixture("search_results.html"))

    assert [c.linkedin_id for c in cards] == ["111", "222", "333"]


def test_fixture_fields_of_each_card() -> None:
    first, second, third = extract_cards(_fixture("search_results.html"))

    assert (first.title, first.company, first.location) == (
        "Backend Developer",
        "Acme Ficticia",
        "Madrid, España",
    )
    assert (second.title, second.company, second.location) == (
        "Data Engineer",
        "Ejemplo S.L.",
        "Barcelona",
    )
    assert (third.title, third.company, third.location) == (
        "Python Engineer",
        "Muestra Labs",
        None,
    )


def test_fixture_drops_card_without_id_and_script_text() -> None:
    cards = extract_cards(_fixture("search_results.html"))

    assert all(c.title != "Sin identificador" for c in cards)
    assert all("Script Corp" not in (c.company, c.title) for c in cards)


def test_empty_page_gives_empty_tuple() -> None:
    assert extract_cards(_fixture("empty_results.html")) == ()
    assert extract_cards("") == ()


@pytest.mark.parametrize(
    "href",
    [
        "/jobs/view/123",
        "/jobs/view/123/",
        "/jobs/view/123?trk=abc",
        "/jobs/view/123/?trk=abc",
        "/jobs/view/123#top",
        "https://www.linkedin.com/jobs/view/123",
        "https://www.linkedin.com/jobs/view/123/?refId=x&trk=y",
    ],
)
def test_link_variants_give_same_id_and_canonical_url(href: str) -> None:
    (card,) = extract_cards(_card(href))

    assert card.linkedin_id == "123"
    assert card.url == CANONICAL.format("123")
    assert card.modality is Modality.UNKNOWN


@pytest.mark.parametrize(
    "href", ["/jobs/view/", "/jobs/view/?trk=1", "/jobs/view", "/jobs/"]
)
def test_link_without_id_is_discarded(href: str) -> None:
    assert extract_cards(_card(href)) == ()


def test_duplicate_id_first_wins() -> None:
    html = _card("/jobs/view/5", "Primera", "<p>Uno</p><p>Madrid</p>") + _card(
        "/jobs/view/5", "Segunda", "<p>Dos</p><p>Sevilla</p>"
    )

    (card,) = extract_cards(html)

    assert (card.title, card.company, card.location) == ("Primera", "Uno", "Madrid")


def test_order_follows_document_not_id() -> None:
    html = _card("/jobs/view/9") + _card("/jobs/view/2") + _card("/jobs/view/5")

    assert [c.linkedin_id for c in extract_cards(html)] == ["9", "2", "5"]


def test_nested_card_uses_innermost_ancestor_with_text_outside_link() -> None:
    html = (
        "<ul><li><div><section>"
        '<div><a href="/jobs/view/1">Titulo</a></div>'
        "<div><span>Acme</span><span>Madrid</span></div>"
        "</section></div></li></ul>"
    )

    (card,) = extract_cards(html)

    assert (card.title, card.company, card.location) == ("Titulo", "Acme", "Madrid")


def test_card_does_not_cross_into_container_with_other_id() -> None:
    html = (
        "<ul><li>"
        '<div><a href="/jobs/view/1">Uno</a></div>'
        '<div><a href="/jobs/view/2">Dos</a><span>Beta</span><span>Cadiz</span></div>'
        "</li></ul>"
    )

    first, second = extract_cards(html)

    assert (first.title, first.company, first.location) == ("Uno", "", None)
    assert (second.title, second.company, second.location) == ("Dos", "Beta", "Cadiz")


def test_several_links_of_same_id_count_as_inside_link() -> None:
    html = (
        "<div>"
        '<a href="/jobs/view/7"><img alt=""></a>'
        '<a href="/jobs/view/7?x=1">Titulo</a>'
        "<p>Acme</p><p>Madrid</p></div>"
    )

    (card,) = extract_cards(html)

    assert (card.title, card.company, card.location) == ("Titulo", "Acme", "Madrid")


def test_title_is_empty_without_text_in_link() -> None:
    html = '<div><a href="/jobs/view/8"><img alt=""></a><p>Acme</p><p>Madrid</p></div>'

    (card,) = extract_cards(html)

    assert card.title == ""
    assert card.company == "Acme"
    assert card.location == "Madrid"


def test_title_is_first_line_inside_link() -> None:
    html = _card("/jobs/view/3", "<span>Primera</span><span>Segunda</span>")

    (card,) = extract_cards(html)

    assert card.title == "Primera"


def test_company_differs_from_title_when_text_repeats_outside_link() -> None:
    html = _card("/jobs/view/4", "Backend", "<p>Backend</p><p>Acme</p><p>Madrid</p>")

    (card,) = extract_cards(html)

    assert (card.company, card.location) == ("Acme", "Madrid")


def test_card_without_company_is_kept() -> None:
    (card,) = extract_cards(_card("/jobs/view/6", rest=""))

    assert card.title == "Titulo"
    assert card.company == ""
    assert card.location is None


def test_card_without_location_has_none() -> None:
    (card,) = extract_cards(_card("/jobs/view/6", rest="<p>Acme</p>"))

    assert card.company == "Acme"
    assert card.location is None


@pytest.mark.parametrize(
    "hidden",
    [
        "<script>Oculta</script>",
        "<style>Oculta</style>",
        "<noscript>Oculta</noscript>",
        '<span aria-hidden="true">Oculta</span>',
        "<span hidden>Oculta</span>",
        '<span style="display:none">Oculta</span>',
    ],
)
def test_hidden_text_does_not_become_company_or_location(hidden: str) -> None:
    html = _card("/jobs/view/1", rest=f"{hidden}<p>Acme</p><p>Madrid</p>")

    (card,) = extract_cards(html)

    assert (card.company, card.location) == ("Acme", "Madrid")


def test_hidden_input_text_is_ignored() -> None:
    html = _card("/jobs/view/1", rest='<input type="hidden" value="Oculta"><p>Acme</p>')

    (card,) = extract_cards(html)

    assert (card.company, card.location) == ("Acme", None)


def test_hidden_link_is_not_a_card() -> None:
    html = '<div aria-hidden="true"><a href="/jobs/view/1">Uno</a><p>Acme</p></div>'

    assert extract_cards(html) == ()


def test_css_classes_are_not_needed() -> None:
    html = (
        '<div class="zzz"><a class="qqq" href="/jobs/view/1">Titulo</a>'
        "<b>Acme</b></div>"
    )

    (card,) = extract_cards(html)

    assert (card.title, card.company) == ("Titulo", "Acme")
