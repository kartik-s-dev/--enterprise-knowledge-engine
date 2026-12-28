
import unittest

from app.ingestion.pipeline import run_ingestion


class IngestionRepeatabilityTests(unittest.TestCase):

    def test_repeated_ingestion_produces_identical_chunks(self):

        first_run = run_ingestion()
        second_run = run_ingestion()

        first_chunks = first_run["chunks"]
        second_chunks = second_run["chunks"]

        # Both runs should process the same number of documents.
        self.assertEqual(
            first_run["documents_processed"],
            second_run["documents_processed"],
        )

        # Both runs should produce the same number of chunks.
        self.assertEqual(
            first_run["chunks_created"],
            second_run["chunks_created"],
        )

        # Chunk IDs must be unique.
        first_ids = [chunk["chunk_id"] for chunk in first_chunks]
        second_ids = [chunk["chunk_id"] for chunk in second_chunks]

        self.assertEqual(len(first_ids), len(set(first_ids)))
        self.assertEqual(len(second_ids), len(set(second_ids)))

        # Chunk IDs and content must remain identical.
        first_snapshot = {
            chunk["chunk_id"]: chunk
            for chunk in first_chunks
        }

        second_snapshot = {
            chunk["chunk_id"]: chunk
            for chunk in second_chunks
        }

        self.assertEqual(first_snapshot, second_snapshot)

        print("PASS: Repeated ingestion produces identical chunks")
        print("Documents processed:", first_run["documents_processed"])
        print("Chunks created:", first_run["chunks_created"])
        print("Unique chunk IDs:", len(first_ids))


if __name__ == "__main__":

    print("\nINGESTION REPEATABILITY TESTS")
    print("=" * 65)

    unittest.main(verbosity=2)
