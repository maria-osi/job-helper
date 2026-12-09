"""Tarjetas: enlaces, tarjeta anidada, texto oculto, duplicados y orden."""

from pathlib import Path

import pytest

from job_helper.domain.job_cards import extract_cards
from job_helper.domain.job_offer import JobOffer
from job_helper.domain.modality import MODALITY_TEXTS, Modality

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

    assert [c.external_id for c in cards] == ["111", "222", "333"]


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

    assert card.external_id == "123"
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

    assert [c.external_id for c in extract_cards(html)] == ["9", "2", "5"]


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


def _component(
    external_id: str,
    title: str = "Puesto Ficticio",
    company: str = "Acme Ficticia",
    location: str = "Madrid (Híbrido)",
    *,
    verified: bool = False,
    button: bool = True,
    link: bool = False,
) -> str:
    """Tarjeta `componentkey` anidada dos veces, como la describe la issue."""
    key = f'componentkey="job-card-component-ref-{external_id}"'
    first = "" if verified else title
    heading = f'<p><span>{first}</span><span aria-hidden="true">{title}</span></p>'
    dismiss = (
        f'<button aria-label="Descartar empleo «{title}»"><svg></svg></button>'
        if button
        else ""
    )
    body = (
        f"{heading}<div><p>{company}</p></div><p>{location}</p>"
        f"<p><span>Visto</span><span> · </span><span>hace 1 día</span></p>{dismiss}"
    )
    if link:
        body = f'<a href="/jobs/view/{external_id}">{body}</a>'
    return f"<div {key}><div {key}>{body}</div></div>"


def _fields(card: JobOffer) -> tuple[str, str, str | None, Modality]:
    return (card.title, card.company, card.location, card.modality)


def test_component_cards_give_one_offer_per_id_in_document_order() -> None:
    html = (
        _component("902", "Rol Dos", "Beta Falsa", "España (En remoto)", link=True)
        + _component("901", "Rol Uno", "Acme Ficticia", "Madrid (Híbrido)")
        + _component("903", "Rol Tres", "Gamma Inventada", "Sevilla (Presencial)")
        + _component("901", "Repetida", "Otra", "Cádiz")
    )

    cards = extract_cards(html)

    assert [c.external_id for c in cards] == ["902", "901", "903"]
    assert [c.url for c in cards] == [CANONICAL.format(n) for n in (902, 901, 903)]
    assert [_fields(c) for c in cards] == [
        ("Rol Dos", "Beta Falsa", "España", Modality.REMOTE),
        ("Rol Uno", "Acme Ficticia", "Madrid", Modality.HYBRID),
        ("Rol Tres", "Gamma Inventada", "Sevilla", Modality.ONSITE),
    ]


def test_component_cards_replace_job_links() -> None:
    html = _component("901") + _card("/jobs/view/555")

    assert [c.external_id for c in extract_cards(html)] == ["901"]


def test_verified_card_takes_title_from_dismiss_button() -> None:
    (card,) = extract_cards(_component("901", "Rol Verificado", verified=True))

    assert _fields(card) == (
        "Rol Verificado",
        "Acme Ficticia",
        "Madrid",
        Modality.HYBRID,
    )


def test_component_title_falls_back_to_first_visible_line() -> None:
    (card,) = extract_cards(_component("901", "Rol Sin Boton", button=False))

    assert (card.title, card.company, card.location) == (
        "Rol Sin Boton",
        "Acme Ficticia",
        "Madrid",
    )


@pytest.mark.parametrize(
    ("text", "modality"),
    [(t, m) for m, texts in MODALITY_TEXTS.items() for t in texts],
)
def test_component_location_gives_modality(text: str, modality: Modality) -> None:
    (card,) = extract_cards(_component("901", location=f"Madrid ({text.title()})"))

    assert (card.location, card.modality) == ("Madrid", modality)


@pytest.mark.parametrize("location", ["Madrid", "Madrid (Centro)", "Híbrido en Madrid"])
def test_component_location_without_modality_is_kept_whole(location: str) -> None:
    (card,) = extract_cards(_component("901", location=location))

    assert (card.location, card.modality) == (location, Modality.UNKNOWN)


def test_component_card_without_title_is_omitted() -> None:
    empty = '<div componentkey="job-card-component-ref-904"><p> · </p></div>'

    cards = extract_cards(empty + _component("901"))

    assert [c.external_id for c in cards] == ["901"]


@pytest.mark.parametrize("suffix", ["", "abc", "12a"])
def test_componentkey_without_numeric_id_is_not_a_card(suffix: str) -> None:
    key = f"job-card-component-ref-{suffix}"
    html = f'<div componentkey="{key}"><p>No es tarjeta</p></div>'

    assert extract_cards(html) == ()
    assert [c.external_id for c in extract_cards(html + _card("/jobs/view/5"))] == ["5"]


@pytest.mark.parametrize(
    ("body", "company"),
    [("<p>Rol</p>", ""), ("<p>Rol</p><p>Acme Ficticia</p>", "Acme Ficticia")],
)
def test_component_card_without_company_or_location_is_kept(
    body: str, company: str
) -> None:
    html = f'<div componentkey="job-card-component-ref-901">{body}</div>'

    (card,) = extract_cards(html)

    assert _fields(card) == ("Rol", company, None, Modality.UNKNOWN)
