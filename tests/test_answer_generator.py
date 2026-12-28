
from copy import deepcopy
from unittest.mock import patch

from app.generation.answer_generator import AnswerGenerator


def make_context():

    citation = {
        "citation_id": "C1",
        "evidence_type": "hybrid",
        "evidence_types": ["hybrid"],
        "chunk_id": "DOC-001::chunk_0001",
        "document_id": "DOC-001",
        "title": "Payment Incident Report",
        "document_type": "incident_report",
        "version": "1",
        "source_path": "data/raw/incidents/DOC-001.md",
        "access_level": "internal",
        "semantic_entailment_verified": False,
    }

    return {
        "context": (
            "[SOURCE: C1]\n"
            "[TITLE: Payment Incident Report]\n"
            "[CONTENT]\n"
            "The payment processing service experienced degradation."
        ),
        "citations": [citation],
        "graph_relationships": [],
        "selected_chunks": 1,
        "role": "employee",
    }


def run_tests():

    print("\nANSWER GENERATOR TESTS")
    print("=" * 65)

    generator = AnswerGenerator(
        api_key="test-key",
        model="test-model",
    )

    # TEST 1: Missing API key.

    with patch.dict(
        "os.environ",
        {"GEMINI_API_KEY": ""},
        clear=False,
    ):

        try:
            AnswerGenerator(api_key="")
            raise AssertionError("Missing API key should be rejected")

        except ValueError:
            print("PASS: Missing API key rejected")

    # TEST 2: Empty query.

    try:
        generator.generate("", make_context())
        raise AssertionError("Empty query should be rejected")

    except ValueError:
        print("PASS: Empty query rejected")

    # TEST 3: Invalid context.

    try:
        generator.generate("What happened?", None)
        raise AssertionError("Invalid context should be rejected")

    except ValueError:
        print("PASS: Invalid context rejected")

    # TEST 4: Missing context fields.

    try:
        generator.generate(
            "What happened?",
            {"context": "Evidence"},
        )
        raise AssertionError("Missing fields should be rejected")

    except ValueError:
        print("PASS: Missing context fields rejected")

    # TEST 5: No evidence means abstention.

    result = generator.generate(
        "What happened?",
        {
            "context": "",
            "citations": [],
            "role": "employee",
        },
    )

    assert result["status"] == "abstained"
    assert result["validation"]["valid"] is True

    print("PASS: Empty evidence triggers abstention")

    # TEST 6: Gemini API failure.

    with patch.object(
        generator.client.models,
        "generate_content",
        side_effect=RuntimeError("Simulated API failure"),
    ):

        result = generator.generate(
            "What happened?",
            make_context(),
        )

    assert result["status"] == "generation_error"
    assert result["answer"] is None

    print("PASS: Gemini API failure handled")

    # TEST 7: Empty model response.

    class EmptyResponse:
        text = ""

    with patch.object(
        generator.client.models,
        "generate_content",
        return_value=EmptyResponse(),
    ):

        result = generator.generate(
            "What happened?",
            make_context(),
        )

    assert result["status"] == "generation_error"

    print("PASS: Empty model response rejected")

    # TEST 8: Fabricated citation rejected.

    class FakeResponse:
        text = "Payment processing experienced degradation. [C99]"

    with patch.object(
        generator.client.models,
        "generate_content",
        return_value=FakeResponse(),
    ):

        result = generator.generate(
            "What happened?",
            make_context(),
        )

    assert result["status"] == "validation_failed"
    assert result["answer"] is None

    print("PASS: Fabricated model citation rejected")

    # TEST 9: Valid cited answer accepted.

    class ValidResponse:
        text = "Payment processing experienced degradation. [C1]"

    with patch.object(
        generator.client.models,
        "generate_content",
        return_value=ValidResponse(),
    ):

        result = generator.generate(
            "What happened?",
            make_context(),
        )

    assert result["status"] == "success"
    assert result["validation"]["valid"] is True
    assert result["semantic_entailment_verified"] is False

    print("PASS: Valid cited answer accepted")

    # TEST 10: Unauthorized citation rejected BEFORE Gemini call.

    restricted_context = make_context()
    restricted_context["citations"][0]["access_level"] = "restricted"

    with patch.object(
        generator.client.models,
        "generate_content",
    ) as mock_generate:

        result = generator.generate(
            "What happened?",
            restricted_context,
        )

        assert result["status"] == "validation_failed"
        mock_generate.assert_not_called()

    print("PASS: Unauthorized citation blocked before Gemini call")

    # TEST 11: Malformed citation metadata rejected BEFORE Gemini call.

    malformed_context = make_context()
    del malformed_context["citations"][0]["title"]

    with patch.object(
        generator.client.models,
        "generate_content",
    ) as mock_generate:

        result = generator.generate(
            "What happened?",
            malformed_context,
        )

        assert result["status"] == "validation_failed"
        mock_generate.assert_not_called()

    print("PASS: Malformed citation metadata rejected before Gemini call")

    # TEST 12: Explicit Gemini abstention handled correctly.

    class AbstentionResponse:
        text = (
            "I cannot provide a reliable answer because "
            "the available evidence is insufficient."
        )

    with patch.object(
        generator.client.models,
        "generate_content",
        return_value=AbstentionResponse(),
    ):

        result = generator.generate(
            "Who owns this service?",
            make_context(),
        )

    assert result["status"] == "abstained"
    assert result["validation"]["valid"] is True
    assert result["citations"] == []

    print("PASS: Explicit model abstention handled")

    # TEST 13: Exception while reading response.text.

    class BrokenResponse:

        @property
        def text(self):
            raise RuntimeError("Simulated response parsing failure")

    with patch.object(
        generator.client.models,
        "generate_content",
        return_value=BrokenResponse(),
    ):

        result = generator.generate(
            "What happened?",
            make_context(),
        )

    assert result["status"] == "generation_error"
    assert result["answer"] is None

    print("PASS: Response text exception handled")

    # TEST 14: Unused citations must not be returned.

    context_with_two_citations = make_context()

    second_citation = deepcopy(
        context_with_two_citations["citations"][0]
    )

    second_citation["citation_id"] = "C2"
    second_citation["chunk_id"] = "DOC-001::chunk_0002"

    context_with_two_citations["citations"].append(
        second_citation
    )

    context_with_two_citations["context"] += (
        "\n\n[SOURCE: C2]\n"
        "[CONTENT]\n"
        "Additional evidence."
    )

    with patch.object(
        generator.client.models,
        "generate_content",
        return_value=ValidResponse(),
    ):

        result = generator.generate(
            "What happened?",
            context_with_two_citations,
        )

    assert result["status"] == "success"
    assert len(result["citations"]) == 1
    assert result["citations"][0]["citation_id"] == "C1"

    print("PASS: Unused citations excluded from result")

    # TEST 15: Repeated citation references deduplicated in output.

    class RepeatedCitationResponse:
        text = (
            "Payment processing experienced degradation. [C1] "
            "The incident report describes the degradation. [C1]"
        )

    with patch.object(
        generator.client.models,
        "generate_content",
        return_value=RepeatedCitationResponse(),
    ):

        result = generator.generate(
            "What happened?",
            make_context(),
        )

    assert result["status"] == "success"
    assert result["validation"]["valid"] is True
    assert len(result["citations"]) == 1
    assert result["citations"][0]["citation_id"] == "C1"

    print("PASS: Repeated citation references deduplicated")

    print("\nALL 15 ANSWER GENERATOR TESTS PASSED")


if __name__ == "__main__":
    run_tests()
