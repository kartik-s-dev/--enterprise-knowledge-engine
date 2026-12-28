
import csv
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parents[2]
CATALOG_PATH = BASE_DIR / "data" / "catalog" / "documents.csv"


def load_document_metadata():
    if not CATALOG_PATH.is_file():
        raise FileNotFoundError(
            f"Document catalog not found: {CATALOG_PATH}"
        )

    with CATALOG_PATH.open(
        "r", encoding="utf-8-sig", newline=""
    ) as file:
        return list(csv.DictReader(file))


def load_documents():
    metadata_records = load_document_metadata()
    documents = []

    for record in metadata_records:
        document_id = record["document_id"].strip()
        source_path = record["source_path"].strip()

        if not document_id:
            raise ValueError("Document catalog contains an empty document_id")

        if not source_path:
            raise ValueError(
                f"Missing source_path for document {document_id}"
            )

        full_path = (BASE_DIR / source_path).resolve()

        if not full_path.is_relative_to(BASE_DIR):
            raise ValueError(
                f"Source path escapes project directory: {source_path}"
            )

        if not full_path.is_file():
            raise FileNotFoundError(
                f"Source file not found for {document_id}: {full_path}"
            )

        content = full_path.read_text(encoding="utf-8-sig").strip()

        if not content:
            raise ValueError(
                f"Document {document_id} is empty"
            )

        documents.append({
            "document_id": document_id,
            "title": record["title"].strip(),
            "document_type": record["document_type"].strip(),
            "service_id": record["service_id"].strip(),
            "team_id": record["team_id"].strip(),
            "access_level": record["access_level"].strip(),
            "version": record["version"].strip(),
            "source_path": source_path,
            "created_at": record["created_at"].strip(),
            "content": content,
        })

    return documents


if __name__ == "__main__":
    loaded_documents = load_documents()

    print(f"DOCUMENT LOADING PASSED")
    print(f"Total documents loaded: {len(loaded_documents)}")

    for document in loaded_documents:
        print(
            f"{document['document_id']} | "
            f"{document['document_type']} | "
            f"{len(document['content'])} characters"
        )
