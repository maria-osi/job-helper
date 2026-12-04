"""URLs de búsqueda: parámetros, vacíos omitidos, prefijo y duplicados."""

from collections.abc import Callable
from typing import Any
from urllib.parse import parse_qs, urlsplit

from job_helper.domain.criteria import Criteria, Search
from job_helper.domain.modality import Modality
from job_helper.domain.search_urls import BASE_URL, build_search_urls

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
