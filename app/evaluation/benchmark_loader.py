import json
from pathlib import Path
from typing import Any, Iterable

from jsonschema import Draft202012Validator


class BenchmarkValidationError(ValueError):
    """Raised when benchmark data fails validation."""


class BenchmarkLoader:
    """Loads and validates development and test benchmark datasets."""

    VALID_SPLITS = {
        "development": "DEV",
        "test": "TEST",
    }

    def __init__(
        self,
        schema_path: str | Path | None = None,
        benchmark_dir: str | Path | None = None,
    ):
        project_root = Path(__file__).resolve().parents[2]

        self.schema_path = (
            Path(schema_path)
            if schema_path is not None
            else project_root / "data/evaluation/benchmark/schema.json"
        )

        self.benchmark_dir = (
            Path(benchmark_dir)
            if benchmark_dir is not None
            else project_root / "data/evaluation/benchmark"
        )

        self.schema = self._load_schema()
        Draft202012Validator.check_schema(self.schema)
        self.validator = Draft202012Validator(self.schema)

    def _load_schema(self) -> dict[str, Any]:
        if not self.schema_path.is_file():
            raise FileNotFoundError(
                f"Benchmark schema not found: {self.schema_path}"
            )

        try:
            with self.schema_path.open("r", encoding="utf-8-sig") as file:
                schema = json.load(file)

        except json.JSONDecodeError as exc:
            raise BenchmarkValidationError(
                f"Invalid JSON in schema file: {exc}"
            ) from exc

        if not isinstance(schema, dict):
            raise BenchmarkValidationError(
                "Benchmark schema must contain a JSON object."
            )

        return schema

    def validate_record(
        self,
        record: dict[str, Any],
        source: str = "<memory>",
        line_number: int = 0,
    ) -> None:
        errors = sorted(
            self.validator.iter_errors(record),
            key=lambda error: list(error.absolute_path),
        )

        if errors:
            details = []

            for error in errors:
                location = ".".join(
                    str(part) for part in error.absolute_path
                ) or "<record>"

                details.append(f"{location}: {error.message}")

            raise BenchmarkValidationError(
                f"Invalid benchmark record in {source}, "
                f"line {line_number}:\n"
                + "\n".join(details)
            )

        self._validate_split_identity(record, source, line_number)

    def _validate_split_identity(
        self,
        record: dict[str, Any],
        source: str,
        line_number: int,
    ) -> None:
        split = record["split"]
        question_id = record["question_id"]

        expected_prefix = self.VALID_SPLITS[split]

        if not question_id.startswith(expected_prefix + "-"):
            raise BenchmarkValidationError(
                f"Split/ID mismatch in {source}, line {line_number}: "
                f"split='{split}' requires IDs beginning with "
                f"'{expected_prefix}-', got '{question_id}'."
            )

    def validate_benchmark(
        self,
        records: Iterable[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        validated_records = []
        seen_ids = set()

        for index, record in enumerate(records, start=1):
            self.validate_record(
                record,
                source="<memory>",
                line_number=index,
            )

            question_id = record["question_id"]

            if question_id in seen_ids:
                raise BenchmarkValidationError(
                    f"Duplicate question_id found: {question_id}"
                )

            seen_ids.add(question_id)
            validated_records.append(record)

        return validated_records

    def load_file(
        self,
        file_path: str | Path,
    ) -> list[dict[str, Any]]:
        path = Path(file_path)

        if not path.is_file():
            raise FileNotFoundError(
                f"Benchmark file not found: {path}"
            )

        records = []
        seen_ids = set()

        with path.open("r", encoding="utf-8-sig") as file:
            for line_number, line in enumerate(file, start=1):
                if not line.strip():
                    continue

                try:
                    record = json.loads(line)

                except json.JSONDecodeError as exc:
                    raise BenchmarkValidationError(
                        f"Invalid JSON in {path}, line {line_number}: "
                        f"{exc.msg}"
                    ) from exc

                if not isinstance(record, dict):
                    raise BenchmarkValidationError(
                        f"Expected a JSON object in {path}, "
                        f"line {line_number}."
                    )

                self.validate_record(
                    record,
                    source=str(path),
                    line_number=line_number,
                )

                question_id = record["question_id"]

                if question_id in seen_ids:
                    raise BenchmarkValidationError(
                        f"Duplicate question_id '{question_id}' "
                        f"in {path}, line {line_number}."
                    )

                seen_ids.add(question_id)
                records.append(record)

        return records

    def load_split(self, split: str) -> list[dict[str, Any]]:
        if split not in self.VALID_SPLITS:
            raise ValueError(
                f"Unsupported split '{split}'. "
                f"Choose from: {', '.join(self.VALID_SPLITS)}"
            )

        filename = "dev.jsonl" if split == "development" else "test.jsonl"
        file_path = self.benchmark_dir / filename

        records = self.load_file(file_path)

        for index, record in enumerate(records, start=1):
            if record["split"] != split:
                raise BenchmarkValidationError(
                    f"Wrong split in {file_path}, record {index}: "
                    f"expected '{split}', got '{record['split']}'."
                )

        return records

    def load_all(self) -> dict[str, list[dict[str, Any]]]:
        development = self.load_split("development")
        test = self.load_split("test")

        development_ids = {
            record["question_id"] for record in development
        }

        test_ids = {
            record["question_id"] for record in test
        }

        overlap = development_ids.intersection(test_ids)

        if overlap:
            raise BenchmarkValidationError(
                "Question IDs appear in both development and test "
                f"splits: {sorted(overlap)}"
            )

        return {
            "development": development,
            "test": test,
        }
