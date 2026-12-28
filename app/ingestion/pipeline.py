
from app.ingestion.loader import load_documents
from app.ingestion.chunker import chunk_documents, DEFAULT_CHUNK_SIZE


def validate_chunks(chunks, documents):
    errors = []

    document_ids = {doc["document_id"] for doc in documents}
    chunk_ids = set()

    required_fields = [
        "chunk_id",
        "document_id",
        "title",
        "document_type",
        "access_level",
        "source_path",
        "content",
    ]

    for chunk in chunks:
        for field in required_fields:
            if not chunk.get(field):
                errors.append(
                    f"Missing {field} in chunk {chunk.get('chunk_id')}"
                )

        chunk_id = chunk["chunk_id"]
        document_id = chunk["document_id"]

        if chunk_id in chunk_ids:
            errors.append(f"Duplicate chunk ID: {chunk_id}")

        chunk_ids.add(chunk_id)

        if document_id not in document_ids:
            errors.append(
                f"Unknown source document: {document_id}"
            )

        if len(chunk["content"]) > DEFAULT_CHUNK_SIZE:
            errors.append(
                f"Oversized chunk: {chunk_id}"
            )

    return errors


def run_ingestion():
    documents = load_documents()
    chunks = chunk_documents(documents)

    errors = validate_chunks(chunks, documents)

    if errors:
        raise ValueError(
            "INGESTION VALIDATION FAILED:\n" + "\n".join(errors)
        )

    return {
        "documents_processed": len(documents),
        "chunks_created": len(chunks),
        "chunks": chunks,
    }


if __name__ == "__main__":
    result = run_ingestion()

    print("INGESTION PIPELINE PASSED")
    print(f"Documents processed: {result['documents_processed']}")
    print(f"Chunks created: {result['chunks_created']}")
    print("Chunk IDs: UNIQUE")
    print("Document references: VALID")
    print("Required metadata: PRESENT")
    print("Chunk size limits: VALID")
