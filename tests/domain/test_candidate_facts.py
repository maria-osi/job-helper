"""Los cinco hechos fijados en inglés y el límite de lo que se afirma."""

from job_helper.domain.candidate_facts import CLAIM_LIMIT, FIXED_FACTS


def test_five_fixed_facts() -> None:
    joined = " ".join(FIXED_FACTS)

    assert len(FIXED_FACTS) == 5
    for needle in (
        "Servantrip",
        "2015–2018",
        "rag-neoland",
        "delivery-workflow",
        "team collaborations",
        "Python",
        "basic",
        "CS50P",
        "no certificate",
        "Neoland AI Engineering",
        "with certificate",
    ):
        assert needle in joined


def test_facts_and_limit_are_english_and_free_of_docx() -> None:
    text = " ".join((*FIXED_FACTS, CLAIM_LIMIT)).lower()

    assert "docx" not in text
    assert "master cv" in text
    for spanish in ("básico", "sin certificado", "oferta", "afirmes"):
        assert spanish not in text


def test_claim_limit_restricts_to_facts_sources_and_offer() -> None:
    assert "offer" in CLAIM_LIMIT
    assert "Claim nothing" in CLAIM_LIMIT
