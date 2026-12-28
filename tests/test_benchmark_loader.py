import json
import tempfile
import unittest
from pathlib import Path

from app.evaluation.benchmark_loader import (
    BenchmarkLoader,
    BenchmarkValidationError,
)


class TestBenchmarkLoader(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.benchmark_dir = Path(self.temp_dir.name)

        self.loader = BenchmarkLoader(
            benchmark_dir=self.benchmark_dir
        )

        self.valid_record = {
            "question_id": "DEV-001",
            "split": "development",
            "query": "Which services were affected by INC-001?",
            "role": "incident_responder",
            "question_type": "single_hop_incident",
            "expected_answer": "SVC-005 and SVC-007",
            "relevant_docs": ["DOC-001"],
            "expected_entities": ["INC-001", "SVC-005", "SVC-007"],
            "answerable": True,
            "expected_abstention": False,
        }

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_jsonl(self, filename, records):
        path = self.benchmark_dir / filename

        with path.open("w", encoding="utf-8") as file:
            for record in records:
                file.write(json.dumps(record) + "\n")

        return path

    def test_valid_record(self):
        self.loader.validate_record(self.valid_record)

    def test_missing_required_field(self):
        record = self.valid_record.copy()
        del record["query"]

        with self.assertRaises(BenchmarkValidationError):
            self.loader.validate_record(record)

    def test_additional_field_rejected(self):
        record = self.valid_record.copy()
        record["unexpected_field"] = "invalid"

        with self.assertRaises(BenchmarkValidationError):
            self.loader.validate_record(record)

    def test_split_id_mismatch_rejected(self):
        record = self.valid_record.copy()
        record["question_id"] = "TEST-001"

        with self.assertRaises(BenchmarkValidationError):
            self.loader.validate_record(record)

    def test_duplicate_ids_rejected_in_memory(self):
        records = [
            self.valid_record.copy(),
            self.valid_record.copy(),
        ]

        with self.assertRaises(BenchmarkValidationError):
            self.loader.validate_benchmark(records)

    def test_duplicate_ids_rejected_in_file(self):
        self.write_jsonl(
            "dev.jsonl",
            [
                self.valid_record.copy(),
                self.valid_record.copy(),
            ],
        )

        with self.assertRaises(BenchmarkValidationError):
            self.loader.load_file(
                self.benchmark_dir / "dev.jsonl"
            )

    def test_malformed_json_rejected(self):
        path = self.benchmark_dir / "dev.jsonl"
        path.write_text(
            '{"question_id": "DEV-001", invalid json}\n',
            encoding="utf-8",
        )

        with self.assertRaises(BenchmarkValidationError):
            self.loader.load_file(path)

    def test_valid_development_split(self):
        self.write_jsonl(
            "dev.jsonl",
            [self.valid_record],
        )

        records = self.loader.load_split("development")

        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["question_id"], "DEV-001")

    def test_wrong_split_rejected(self):
        record = self.valid_record.copy()
        record["question_id"] = "TEST-001"
        record["split"] = "test"

        self.write_jsonl("dev.jsonl", [record])

        with self.assertRaises(BenchmarkValidationError):
            self.loader.load_split("development")

    def test_blank_lines_are_ignored(self):
        path = self.benchmark_dir / "dev.jsonl"
        path.write_text(
            "\n"
            + json.dumps(self.valid_record)
            + "\n\n",
            encoding="utf-8",
        )

        records = self.loader.load_file(path)

        self.assertEqual(len(records), 1)


if __name__ == "__main__":
    unittest.main()
