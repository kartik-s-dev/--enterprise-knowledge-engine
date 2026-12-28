
from app.generation.citation_validator import CitationValidator


def make_citation(
    citation_id="C1",
    access_level="internal",
):
    return {
        "citation_id": citation_id,
        "chunk_id": "DOC-001::chunk_0001",
        "document_id": "DOC-001",
        "title": "Payment Incident Report",
        "source_path": "data/raw/incidents/DOC-001.md",
        "access_level": access_level,
    }


def run_tests():

    validator = CitationValidator()

    print("\nCITATION VALIDATOR TESTS")
    print("=" * 65)

    # TEST 1: Valid citation.

    result = validator.validate(
        answer=(
            "Payment processing was degraded. [C1]"
        ),
        citations=[make_citation()],
        role="employee",
    )

    assert result["valid"] is True
    print("PASS: Valid citation accepted")

    # TEST 2: Fabricated citation.

    result = validator.validate(
        answer=(
            "Payment processing was degraded. [C99]"
        ),
        citations=[make_citation()],
        role="employee",
    )

    assert result["valid"] is False
    assert any(
        "Unknown or unauthorized citation" in error
        for error in result["errors"]
    )
    print("PASS: Fabricated citation rejected")

    # TEST 3: Missing citation.

    result = validator.validate(
        answer="Payment processing was degraded.",
        citations=[make_citation()],
        role="employee",
    )

    assert result["valid"] is False
    assert any(
        "no valid citation" in error
        for error in result["errors"]
    )
    print("PASS: Missing citation rejected")

    # TEST 4: Multiple sentences.

    result = validator.validate(
        answer=(
            "Payment processing was degraded. [C1] "
            "The incident affected checkout. [C1]"
        ),
        citations=[make_citation()],
        role="employee",
    )

    assert result["valid"] is True
    assert result["sentence_count"] == 2
    print("PASS: Multiple cited sentences accepted")

    # TEST 5: Restricted citation denied.

    result = validator.validate(
        answer=(
            "Payment processing was degraded. [C1]"
        ),
        citations=[
            make_citation(access_level="restricted")
        ],
        role="employee",
    )

    assert result["valid"] is False
    print("PASS: Restricted citation denied to employee")

    # TEST 6: Restricted citation allowed.

    result = validator.validate(
        answer=(
            "Payment processing was degraded. [C1]"
        ),
        citations=[
            make_citation(access_level="restricted")
        ],
        role="incident_responder",
    )

    assert result["valid"] is True
    print("PASS: Restricted citation allowed to responder")

    # TEST 7: Explicit abstention.

    result = validator.validate(
        answer=(
            "I cannot provide a reliable answer because "
            "the available evidence is insufficient."
        ),
        citations=[],
        role="employee",
        abstained=True,
    )

    assert result["valid"] is True
    assert result["abstained"] is True
    print("PASS: Explicit abstention accepted")

    # TEST 8: Duplicate citation IDs.

    result = validator.validate(
        answer="Payment processing was degraded. [C1]",
        citations=[
            make_citation("C1"),
            make_citation("C1"),
        ],
        role="employee",
    )

    assert result["valid"] is False
    print("PASS: Duplicate citation IDs rejected")

    # TEST 9: Empty answer.

    result = validator.validate(
        answer="   ",
        citations=[make_citation()],
        role="employee",
    )

    assert result["valid"] is False
    print("PASS: Empty answer rejected")

    # TEST 10: Semantic entailment is not claimed.

    result = validator.validate(
        answer="Payment processing was degraded. [C1]",
        citations=[make_citation()],
        role="employee",
    )

    assert result["semantic_entailment_verified"] is False
    print("PASS: Semantic entailment not falsely claimed")

    print("\nALL CITATION VALIDATOR TESTS PASSED")


if __name__ == "__main__":
    run_tests()
