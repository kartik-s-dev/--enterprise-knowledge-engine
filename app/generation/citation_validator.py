
import re

from app.security.permissions import (
    UserRole,
    AccessLevel,
    can_access,
)


class CitationValidator:
    """
    Validates citation integrity and citation coverage.

    Important:
    This validator checks whether citations exist and are authorized.
    It does not prove that a source semantically entails a claim.
    """

    CITATION_PATTERN = re.compile(r"\[(C\d+)\]")

    REQUIRED_CITATION_FIELDS = (
        "citation_id",
        "chunk_id",
        "document_id",
        "title",
        "source_path",
        "access_level",
    )

    SENTENCE_SPLIT_PATTERN = re.compile(
        r"(?<=[.!?])\s+(?!\[C\d+\])"
        r"|(?<=\])\s+(?=[A-Z0-9])"
    )

    def validate(
        self,
        answer,
        citations,
        role=None,
        abstained=False,
    ):
        """
        Validate an answer against its citation records.

        Args:
            answer: Generated answer text.
            citations: Citation metadata from ContextBuilder.
            role: Optional user role for authorization checks.
            abstained: True when the answer intentionally abstains.

        Returns:
            Dictionary containing validation status and errors.
        """

        errors = []

        if not isinstance(answer, str) or not answer.strip():
            return self._result(
                False,
                ["Answer must be a non-empty string"],
            )

        if not isinstance(citations, list):
            return self._result(
                False,
                ["Citations must be supplied as a list"],
            )

        if not isinstance(abstained, bool):
            return self._result(
                False,
                ["Abstained must be a boolean"],
            )

        if role is not None:
            try:
                role = UserRole(role)
            except (ValueError, TypeError):
                return self._result(
                    False,
                    ["Invalid user role"],
                )

        citation_map = {}

        # --------------------------------------------------
        # STEP 1: Validate citation records.
        # --------------------------------------------------

        for index, citation in enumerate(citations):

            if not isinstance(citation, dict):
                errors.append(
                    f"Citation record at index {index} is invalid"
                )
                continue

            missing_fields = [
                field
                for field in self.REQUIRED_CITATION_FIELDS
                if not isinstance(citation.get(field), str)
                or not citation[field].strip()
            ]

            if missing_fields:
                errors.append(
                    f"Citation at index {index} has missing fields: "
                    f"{', '.join(missing_fields)}"
                )
                continue

            citation_id = citation["citation_id"]

            if not re.fullmatch(r"C\d+", citation_id):
                errors.append(
                    f"Invalid citation ID: {citation_id}"
                )
                continue

            if citation_id in citation_map:
                errors.append(
                    f"Duplicate citation ID: {citation_id}"
                )
                continue

            try:
                access_level = AccessLevel(
                    citation["access_level"]
                )
            except (ValueError, TypeError):
                errors.append(
                    f"Invalid access level for {citation_id}"
                )
                continue

            if role is not None and not can_access(
                role,
                access_level,
            ):
                errors.append(
                    f"Unauthorized citation: {citation_id}"
                )
                continue

            citation_map[citation_id] = citation

        # --------------------------------------------------
        # STEP 2: Extract citation references from answer.
        # --------------------------------------------------

        used_citation_ids = self.CITATION_PATTERN.findall(answer)

        unknown_citations = sorted(
            set(used_citation_ids) - set(citation_map)
        )

        for citation_id in unknown_citations:
            errors.append(
                f"Unknown or unauthorized citation: [{citation_id}]"
            )

        # --------------------------------------------------
        # STEP 3: Handle explicit abstention.
        # --------------------------------------------------

        if abstained:

            return self._result(
                not errors,
                errors,
                used_citation_ids=used_citation_ids,
                sentence_count=0,
                abstained=True,
            )

        # --------------------------------------------------
        # STEP 4: Check factual sentence citation coverage.
        # --------------------------------------------------

        sentences = self._extract_sentences(answer)

        if not sentences:
            errors.append(
                "Answer contains no verifiable sentences"
            )

        for index, sentence in enumerate(sentences, start=1):

            sentence_citations = (
                self.CITATION_PATTERN.findall(sentence)
            )

            valid_sentence_citations = [
                citation_id
                for citation_id in sentence_citations
                if citation_id in citation_map
            ]

            if not valid_sentence_citations:
                errors.append(
                    f"Sentence {index} has no valid citation"
                )

        return self._result(
            not errors,
            errors,
            used_citation_ids=used_citation_ids,
            sentence_count=len(sentences),
            abstained=False,
        )

    @staticmethod
    def _extract_sentences(answer):
        """
        Split answer into sentence-like units.

        Each non-empty line is treated as a separate unit.
        Headings are excluded.
        """

        sentences = []

        for line in answer.splitlines():

            line = line.strip()

            if not line:
                continue

            if line.startswith("#"):
                continue

            if line.endswith(":") and "[" not in line:
                continue

            parts = CitationValidator.SENTENCE_SPLIT_PATTERN.split(
                line
            )

            for part in parts:

                part = part.strip()

                if part:
                    sentences.append(part)

        return sentences

    @staticmethod
    def _result(
        valid,
        errors,
        used_citation_ids=None,
        sentence_count=0,
        abstained=False,
    ):
        return {
            "valid": valid,
            "errors": errors,
            "used_citation_ids": (
                used_citation_ids or []
            ),
            "sentence_count": sentence_count,
            "abstained": abstained,
            "semantic_entailment_verified": False,
        }
