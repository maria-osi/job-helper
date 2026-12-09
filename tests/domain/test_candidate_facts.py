"""Los cinco hechos fijados de RF-05 y el límite de lo que se afirma."""

from job_helper.domain.candidate_facts import CLAIM_LIMIT, FIXED_FACTS


def test_five_fixed_facts() -> None:
    joined = " ".join(FIXED_FACTS)

    assert len(FIXED_FACTS) == 5
    for needle in (
        "Servantrip",
        "2015–2018",
        "rag-neoland",
        "delivery-workflow",
        "Python",
        "básico",
        "CS50P",
        "sin certificado",
        "Neoland AI Engineering",
        "con certificado",
    ):
        assert needle in joined


def test_claim_limit_restricts_to_facts_sources_and_offer() -> None:
    assert "oferta" in CLAIM_LIMIT
    assert "No afirmes" in CLAIM_LIMIT
