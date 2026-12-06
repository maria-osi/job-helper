"""URLs de búsqueda: parámetros, vacíos omitidos, prefijo y duplicados."""

from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest

from job_helper.domain.criteria import Criteria, Search
from job_helper.domain.modality import MODALITY_TEXTS, Modality
from job_helper.domain.search_urls import (
    BASE_URL,
    SearchTarget,
    build_search_targets,
    build_search_urls,
)

CriteriaFactory = Callable[..., Criteria]


def _search(**changes: Any) -> Search:
    fields: dict[str, Any] = {
        "roles": ("backend developer",),
        "locations": ("Madrid",),
        "modalities": (Modality.REMOTE,),
        "posted_within": "r86400",
    }
    fields.update(changes)
    return Search(**fields)


def _query(url: str) -> dict[str, list[str]]:
    return parse_qs(urlsplit(url).query, keep_blank_values=True)


def _build(
    criteria: CriteriaFactory, *searches: Search, **changes: Any
) -> tuple[str, ...]:
    return build_search_urls(criteria(searches=searches, **changes))


def test_url_has_all_parameters(criteria: CriteriaFactory) -> None:
    search = _search(
        roles=("backend developer", "python engineer"),
        locations=("Madrid", "Barcelona"),
        modalities=(Modality.ONSITE, Modality.REMOTE, Modality.HYBRID),
        posted_within="r86400",
    )

    (url,) = _build(criteria, search)

    assert url.startswith(f"{BASE_URL}?")
    assert _query(url) == {
        "keywords": ["backend developer OR python engineer"],
        "location": ["Madrid OR Barcelona"],
        "f_TPR": ["r86400"],
        "f_WT": ["1,2,3"],
    }
    assert "f_WT=1%2C2%2C3" in url
    assert "keywords=backend%20developer%20OR%20python%20engineer" in url


def test_empty_parameters_are_omitted(criteria: CriteriaFactory) -> None:
    only_unknown = _search(modalities=(Modality.UNKNOWN,))
    no_posted = _search(posted_within="")

    urls = _build(criteria, only_unknown, no_posted)

    assert "f_WT" not in _query(urls[0])
    assert "f_TPR" not in _query(urls[1])
    for url in urls:
        assert all(value != [""] for value in _query(url).values())


def test_unknown_adds_no_code_among_others(criteria: CriteriaFactory) -> None:
    search = _search(modalities=(Modality.UNKNOWN, Modality.REMOTE))

    (url,) = _build(criteria, search)

    assert _query(url)["f_WT"] == ["2"]


def test_f_tpr_prefix_is_removed(criteria: CriteriaFactory) -> None:
    with_prefix = _search(posted_within="f_TPR=r86400")
    without_prefix = _search(posted_within="r86400")

    (prefixed,) = _build(criteria, with_prefix)
    (plain,) = _build(criteria, without_prefix)

    assert _query(prefixed)["f_TPR"] == ["r86400"]
    assert "f_TPR%3D" not in prefixed
    assert prefixed == plain


def test_searches_keep_order_without_duplicates(criteria: CriteriaFactory) -> None:
    first = _search(roles=("alpha",))
    second = _search(roles=("beta",))

    urls = _build(criteria, first, second, _search(roles=("alpha",)))

    assert len(urls) == 2
    assert _query(urls[0])["keywords"] == ["alpha"]
    assert _query(urls[1])["keywords"] == ["beta"]


def test_languages_add_no_parameter(criteria: CriteriaFactory) -> None:
    search = _search()

    with_languages = _build(criteria, search, accepted_languages=("es", "en"))
    without_languages = _build(criteria, search, accepted_languages=())

    assert with_languages == without_languages
    assert set(_query(with_languages[0])) == {"keywords", "location", "f_TPR", "f_WT"}


def test_no_searches_gives_empty_tuple(criteria: CriteriaFactory) -> None:
    assert _build(criteria) == ()


def test_empty_search_is_the_base_url(criteria: CriteriaFactory) -> None:
    empty = _search(roles=(), locations=(), modalities=(), posted_within="")

    assert _build(criteria, empty) == (BASE_URL,)


def test_posted_within_only_prefix_or_blank_is_omitted(
    criteria: CriteriaFactory,
) -> None:
    only_prefix = _search(posted_within="f_TPR=")
    blank = _search(posted_within="   ")

    urls = _build(criteria, only_prefix, blank)

    for url in urls:
        assert "f_TPR" not in _query(url)


def test_search_targets_split_url_and_keywords(criteria: CriteriaFactory) -> None:
    search = _search(
        roles=("Python Developer", "Data Engineer"),
        locations=("Madrid",),
        modalities=(Modality.REMOTE, Modality.HYBRID),
        posted_within="r86400",
    )

    (target,) = build_search_targets(criteria(searches=(search,)))

    assert "Python Developer" in target.keywords
    assert "Data Engineer" in target.keywords
    assert " OR " not in target.keywords
    assert _query(target.url) == {
        "location": ["Madrid"],
        "f_TPR": ["r86400"],
        "f_WT": ["2,3"],
    }
    assert "keywords" not in target.url
    assert target.url.startswith(f"{BASE_URL}?")


def test_search_targets_omit_empty_parameters(criteria: CriteriaFactory) -> None:
    empty = _search(roles=(), locations=(), modalities=(), posted_within="")

    assert build_search_targets(criteria(searches=(empty,))) == (
        SearchTarget(url=BASE_URL, keywords=""),
    )


def test_search_targets_keep_order_without_duplicates(
    criteria: CriteriaFactory,
) -> None:
    first = _search(roles=("alpha",))
    second = _search(roles=("beta",))

    targets = build_search_targets(
        criteria(searches=(first, second, _search(roles=("alpha",))))
    )

    assert len(targets) == 2
    assert "alpha" in targets[0].keywords
    assert "beta" in targets[1].keywords
    assert build_search_targets(criteria(searches=())) == ()


def test_search_targets_share_url_when_only_keywords_differ(
    criteria: CriteriaFactory,
) -> None:
    targets = build_search_targets(
        criteria(searches=(_search(roles=("alpha",)), _search(roles=("beta",))))
    )

    assert len(targets) == 2
    assert targets[0].url == targets[1].url


def test_build_search_urls_still_carries_keywords(criteria: CriteriaFactory) -> None:
    (url,) = build_search_urls(criteria(searches=(_search(roles=("alpha",)),)))

    assert _query(url)["keywords"] == ["alpha"]


def test_search_target_is_frozen() -> None:
    target = SearchTarget(url=BASE_URL, keywords="x")

    try:
        target.url = "y"  # type: ignore[misc]
    except AttributeError:
        return
    raise AssertionError("SearchTarget debe ser inmutable")


def _phrase(criteria: CriteriaFactory, **changes: Any) -> str:
    (target,) = build_search_targets(criteria(searches=(_search(**changes),)))
    return target.keywords


def _written(modality: Modality) -> str:
    return MODALITY_TEXTS[modality][0]


_NOTHING: dict[str, Any] = {
    "roles": (),
    "locations": (),
    "modalities": (),
    "posted_within": "",
}


def test_phrase_has_the_four_criteria(criteria: CriteriaFactory) -> None:
    text = _phrase(
        criteria,
        roles=("Rol Alfa", "Rol Beta"),
        locations=("Ciudad Falsa",),
        modalities=(Modality.REMOTE, Modality.HYBRID),
        posted_within="f_TPR=r86400",
    )

    for expected in (
        "Rol Alfa",
        "Rol Beta",
        "Ciudad Falsa",
        _written(Modality.REMOTE),
        _written(Modality.HYBRID),
        "24 horas",
    ):
        assert expected in text
    assert _written(Modality.ONSITE) not in text
    assert " OR " not in text
    assert "r86400" not in text


@pytest.mark.parametrize(
    ("posted", "amount", "unit"),
    [
        ("r86400", "24", "horas"),
        ("f_TPR=r86400", "24", "horas"),
        ("r7200", "2", "horas"),
        ("r5400", "2", "horas"),
        ("r90000", "25", "horas"),
        ("r172800", "2", "días"),
        ("r604800", "7", "días"),
        ("f_TPR=r2592000", "30", "días"),
    ],
)
def test_phrase_expresses_age_in_hours_or_days(
    criteria: CriteriaFactory, posted: str, amount: str, unit: str
) -> None:
    text = _phrase(criteria, posted_within=posted)

    assert f"{amount} {unit}" in text


@pytest.mark.parametrize("posted", ["r3600", "r1"])
def test_phrase_expresses_up_to_one_hour(
    criteria: CriteriaFactory, posted: str
) -> None:
    assert "hora" in _phrase(criteria, posted_within=posted)


@pytest.mark.parametrize(
    "posted", ["", "   ", "f_TPR=", "r0", "86400", "r-5", "r1.5", "semana"]
)
def test_phrase_ignores_age_with_other_format(
    criteria: CriteriaFactory, posted: str
) -> None:
    text = _phrase(criteria, posted_within=posted)

    assert text == _phrase(criteria, posted_within="")
    assert not any(character.isdigit() for character in text)


def test_phrase_ignores_unknown_modality(criteria: CriteriaFactory) -> None:
    text = _phrase(criteria, modalities=(Modality.UNKNOWN,), posted_within="")

    assert text == _phrase(criteria, modalities=(), posted_within="")
    assert "unknown" not in text
    for modality in MODALITY_TEXTS:
        assert _written(modality) not in text


def test_phrase_without_roles_keeps_the_rest(criteria: CriteriaFactory) -> None:
    text = _phrase(criteria, roles=())

    assert "Madrid" in text
    assert _written(Modality.REMOTE) in text
    assert "24 horas" in text


@pytest.mark.parametrize(
    "changes",
    [
        {},
        {"modalities": (Modality.UNKNOWN,)},
        {"roles": ("  ",), "locations": ("",), "posted_within": "semana"},
    ],
)
def test_phrase_is_empty_when_nothing_contributes(
    criteria: CriteriaFactory, changes: dict[str, Any]
) -> None:
    assert _phrase(criteria, **(_NOTHING | changes)) == ""


def test_phrase_ignores_the_rest_of_the_criteria(criteria: CriteriaFactory) -> None:
    with_languages = build_search_targets(
        criteria(searches=(_search(),), accepted_languages=("idioma ficticio",))
    )
    without_languages = build_search_targets(
        criteria(searches=(_search(),), accepted_languages=())
    )

    assert with_languages == without_languages
