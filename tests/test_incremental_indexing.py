
import tempfile
import unittest
from pathlib import Path

from app.retrieval.vector_store import (
    VectorStore,
    COLLECTION_NAME,
    VECTOR_SIZE,
)


class FakeEmbeddingModel:
    """Deterministic embedding model for isolated tests."""

    def __init__(self):
        self.calls = 0
        self.encoded_texts = []

    def encode(self, texts):

        self.calls += 1
        self.encoded_texts.extend(texts)

        embeddings = []

        for text in texts:
            vector = [0.0] * VECTOR_SIZE
            vector[0] = float(len(text)) / 100.0
            vector[1] = 1.0
            embeddings.append(vector)

        return embeddings


def make_chunk(chunk_id, content, title=None):

    return {
        "chunk_id": chunk_id,
        "document_id": "DOC-TEST-001",
        "title": title or "Test Document",
        "document_type": "incident_report",
        "access_level": "internal",
        "source_path": "data/raw/test.md",
        "content": content,
        "service_id": "SVC-001",
        "team_id": "TEAM-001",
        "version": "1",
    }


class IncrementalIndexingTests(unittest.TestCase):

    def setUp(self):

        self.temp_dir = tempfile.TemporaryDirectory()

        self.store = VectorStore(
            storage_path=str(Path(self.temp_dir.name) / "qdrant")
        )

        self.embedding_model = FakeEmbeddingModel()

    def tearDown(self):

        self.store.close()
        self.temp_dir.cleanup()

    def get_all_records(self):

        records, _ = self.store.client.scroll(
            collection_name=COLLECTION_NAME,
            limit=100,
            with_payload=True,
            with_vectors=False,
        )

        return records

    def test_initial_indexing(self):

        chunks = [
            make_chunk("DOC-TEST-001::chunk_0001", "Payment service issue"),
            make_chunk("DOC-TEST-001::chunk_0002", "Database service issue"),
        ]

        result = self.store.sync_chunks(
            chunks,
            self.embedding_model,
        )

        self.assertEqual(result["total_chunks"], 2)
        self.assertEqual(result["new_or_changed"], 2)
        self.assertEqual(result["embeddings_generated"], 2)
        self.assertEqual(result["unchanged_reused"], 0)
        self.assertEqual(self.embedding_model.calls, 1)
        self.assertEqual(len(self.get_all_records()), 2)

        print("PASS: Initial indexing creates embeddings")

    def test_unchanged_chunks_reuse_embeddings(self):

        chunks = [
            make_chunk("DOC-TEST-001::chunk_0001", "Payment service issue"),
            make_chunk("DOC-TEST-001::chunk_0002", "Database service issue"),
        ]

        self.store.sync_chunks(chunks, self.embedding_model)

        result = self.store.sync_chunks(
            chunks,
            self.embedding_model,
        )

        self.assertEqual(result["unchanged_reused"], 2)
        self.assertEqual(result["new_or_changed"], 0)
        self.assertEqual(result["embeddings_generated"], 0)
        self.assertEqual(self.embedding_model.calls, 1)

        print("PASS: Unchanged chunks reuse existing embeddings")

    def test_changed_and_new_chunks_are_embedded(self):

        original_chunks = [
            make_chunk("DOC-TEST-001::chunk_0001", "Original payment issue"),
            make_chunk("DOC-TEST-001::chunk_0002", "Database service issue"),
        ]

        self.store.sync_chunks(
            original_chunks,
            self.embedding_model,
        )

        updated_chunks = [
            make_chunk("DOC-TEST-001::chunk_0001", "Updated payment issue"),
            make_chunk("DOC-TEST-001::chunk_0003", "New gateway issue"),
        ]

        result = self.store.sync_chunks(
            updated_chunks,
            self.embedding_model,
        )

        self.assertEqual(result["new_or_changed"], 2)
        self.assertEqual(result["embeddings_generated"], 2)
        self.assertEqual(result["unchanged_reused"], 0)
        self.assertEqual(result["stale_deleted"], 1)
        self.assertEqual(self.embedding_model.calls, 2)
        self.assertEqual(len(self.get_all_records()), 2)

        print("PASS: Changed and new chunks are re-embedded")
        print("PASS: Removed chunks are deleted")

    def test_metadata_update_does_not_reembed(self):

        original = make_chunk(
            "DOC-TEST-001::chunk_0001",
            "Payment service issue",
            title="Original title",
        )

        self.store.sync_chunks(
            [original],
            self.embedding_model,
        )

        updated = make_chunk(
            "DOC-TEST-001::chunk_0001",
            "Payment service issue",
            title="Updated title",
        )

        result = self.store.sync_chunks(
            [updated],
            self.embedding_model,
        )

        records = self.get_all_records()

        self.assertEqual(result["unchanged_reused"], 1)
        self.assertEqual(result["embeddings_generated"], 0)
        self.assertEqual(result["metadata_refreshed"], 1)
        self.assertEqual(self.embedding_model.calls, 1)
        self.assertEqual(records[0].payload["title"], "Updated title")

        print("PASS: Metadata updates do not regenerate embeddings")

    def test_empty_input_preserves_existing_records(self):

        chunks = [
            make_chunk("DOC-TEST-001::chunk_0001", "Payment service issue"),
        ]

        self.store.sync_chunks(chunks, self.embedding_model)

        with self.assertRaises(ValueError):
            self.store.sync_chunks([], self.embedding_model)

        self.assertEqual(len(self.get_all_records()), 1)

        print("PASS: Empty input cannot delete existing records")

    def test_duplicate_chunk_ids_are_rejected(self):

        chunk = make_chunk(
            "DOC-TEST-001::chunk_0001",
            "Payment service issue",
        )

        with self.assertRaises(ValueError):
            self.store.sync_chunks(
                [chunk, chunk.copy()],
                self.embedding_model,
            )

        self.assertEqual(len(self.get_all_records()), 0)
        self.assertEqual(self.embedding_model.calls, 0)

        print("PASS: Duplicate chunk IDs are rejected")

    def test_invalid_embedding_count_is_rejected(self):

        class BrokenEmbeddingModel:

            def encode(self, texts):
                return []

        chunk = make_chunk(
            "DOC-TEST-001::chunk_0001",
            "Payment service issue",
        )

        with self.assertRaises(ValueError):
            self.store.sync_chunks(
                [chunk],
                BrokenEmbeddingModel(),
            )

        self.assertEqual(len(self.get_all_records()), 0)

        print("PASS: Invalid embedding count is rejected")


if __name__ == "__main__":

    print("\nINCREMENTAL INDEXING TESTS")
    print("=" * 65)

    unittest.main(verbosity=2)
