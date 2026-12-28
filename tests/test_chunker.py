
import unittest

from app.ingestion.chunker import (
    chunk_document,
    chunk_documents,
    DEFAULT_CHUNK_SIZE,
)


class ChunkerTests(unittest.TestCase):

    def create_document(self, content):
        return {
            "document_id": "TEST-DOC-001",
            "title": "Test Document",
            "document_type": "service_catalog",
            "service_id": "",
            "team_id": "",
            "access_level": "internal",
            "version": "1",
            "source_path": "data/raw/test.md",
            "content": content,
        }

    def test_short_document_creates_one_chunk(self):
        document = self.create_document(
            "# Test Document\n\nThis is a short document."
        )

        chunks = chunk_document(document)

        self.assertEqual(len(chunks), 1)
        self.assertIn("This is a short document.", chunks[0]["content"])

    def test_chunk_size_limit_is_preserved(self):
        document = self.create_document(
            "\n".join(["A" * 100 for _ in range(30)])
        )

        chunks = chunk_document(document)

        self.assertGreater(len(chunks), 1)

        for chunk in chunks:
            self.assertLessEqual(
                len(chunk["content"]),
                DEFAULT_CHUNK_SIZE,
            )

    def test_chunk_ids_are_unique_and_deterministic(self):
        document = self.create_document(
            "\n".join(["Sample line " + str(i) for i in range(100)])
        )

        first = chunk_document(document)
        second = chunk_document(document)

        first_ids = [chunk["chunk_id"] for chunk in first]
        second_ids = [chunk["chunk_id"] for chunk in second]

        self.assertEqual(first_ids, second_ids)
        self.assertEqual(len(first_ids), len(set(first_ids)))

    def test_chunk_metadata_is_preserved(self):
        document = self.create_document("Sample content")

        chunks = chunk_document(document)

        self.assertEqual(chunks[0]["document_id"], "TEST-DOC-001")
        self.assertEqual(chunks[0]["title"], "Test Document")
        self.assertEqual(chunks[0]["document_type"], "service_catalog")
        self.assertEqual(chunks[0]["access_level"], "internal")
        self.assertEqual(chunks[0]["source_path"], "data/raw/test.md")

    def test_long_lines_are_preserved_without_oversized_chunks(self):
        long_line = "X" * 2000
        document = self.create_document(long_line)

        chunks = chunk_document(document)

        combined_content = "\n".join(
            chunk["content"] for chunk in chunks
        )

        for start in range(0, len(long_line), DEFAULT_CHUNK_SIZE):
            segment = long_line[start:start + DEFAULT_CHUNK_SIZE]
            self.assertIn(segment, combined_content)

        for chunk in chunks:
            self.assertLessEqual(
                len(chunk["content"]),
                DEFAULT_CHUNK_SIZE,
            )

    def test_markdown_table_rows_are_preserved(self):
        rows = [
            "| Service ID | Service Name | Owner Team |",
            "|---|---|---|",
        ]

        rows.extend(
            f"| SVC-{i:03d} | Service {i} | TEAM-001 |"
            for i in range(1, 30)
        )

        document = self.create_document("\n".join(rows))
        chunks = chunk_document(document)

        combined_content = "\n".join(
            chunk["content"] for chunk in chunks
        )

        for row in rows:
            self.assertIn(row, combined_content)

    def test_service_ownership_table_headers_repeat(self):
        heading = "## Service Ownership"
        header = "| Service ID | Service Name | Owner Team |"
        separator = "|---|---|---|"

        rows = [
            f"| SVC-{i:03d} | Service {i} | TEAM-001 |"
            for i in range(1, 30)
        ]

        content = "\n".join([
            heading,
            "",
            header,
            separator,
            *rows,
        ])

        chunks = chunk_document(self.create_document(content))

        data_chunks = [
            chunk for chunk in chunks
            if any(row in chunk["content"] for row in rows)
        ]

        self.assertGreater(len(data_chunks), 1)

        for chunk in data_chunks:
            self.assertIn(heading, chunk["content"])
            self.assertIn(header, chunk["content"])
            self.assertIn(separator, chunk["content"])

    def test_dependency_table_headers_repeat(self):
        heading = "## Dependency Relationships"
        header = "| Source Service | Depends On |"
        separator = "|---|---|"

        rows = [
            f"| SVC-{i:03d} | SVC-{i + 1:03d} |"
            for i in range(1, 60)
        ]

        content = "\n".join([
            heading,
            "",
            header,
            separator,
            *rows,
        ])

        chunks = chunk_document(self.create_document(content))

        data_chunks = [
            chunk for chunk in chunks
            if any(row in chunk["content"] for row in rows)
        ]

        self.assertGreater(len(data_chunks), 1)

        for chunk in data_chunks:
            self.assertIn(heading, chunk["content"])
            self.assertIn(header, chunk["content"])
            self.assertIn(separator, chunk["content"])

    def test_chunk_documents_processes_multiple_documents(self):
        documents = [
            self.create_document("Document one"),
            {
                **self.create_document("Document two"),
                "document_id": "TEST-DOC-002",
            },
        ]

        chunks = chunk_documents(documents)

        document_ids = {
            chunk["document_id"] for chunk in chunks
        }

        self.assertEqual(
            document_ids,
            {"TEST-DOC-001", "TEST-DOC-002"},
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
