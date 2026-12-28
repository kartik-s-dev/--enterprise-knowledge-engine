
import hashlib
import math
import uuid

from qdrant_client import QdrantClient, models

from app.security.permissions import UserRole, ROLE_ACCESS


COLLECTION_NAME = "enterprise_knowledge"
VECTOR_SIZE = 384

REQUIRED_FIELDS = [
    "chunk_id",
    "document_id",
    "title",
    "document_type",
    "access_level",
    "source_path",
    "content",
]


class VectorStore:

    def __init__(self, storage_path="data/qdrant"):

        self.client = None
        self.closed = False

        try:
            self.client = QdrantClient(path=storage_path)
            self.create_collection()

        except Exception:
            if self.client is not None:
                try:
                    self.client.close()
                except Exception:
                    pass

            self.closed = True
            raise

    def _ensure_open(self):

        if self.closed or self.client is None:
            raise RuntimeError("VectorStore is closed")

    @staticmethod
    def _validate_vector(vector, name="Vector"):

        if hasattr(vector, "tolist"):
            vector = vector.tolist()

        if not isinstance(vector, (list, tuple)):
            raise ValueError(f"{name} must be a list or array")

        if len(vector) != VECTOR_SIZE:
            raise ValueError(
                f"{name} must contain exactly {VECTOR_SIZE} dimensions"
            )

        validated = []

        for value in vector:

            if isinstance(value, bool):
                raise ValueError(f"{name} contains an invalid value")

            try:
                number = float(value)
            except (TypeError, ValueError):
                raise ValueError(f"{name} contains a non-numeric value")

            if not math.isfinite(number):
                raise ValueError(f"{name} contains a non-finite value")

            validated.append(number)

        return validated

    @staticmethod
    def _point_id(chunk_id):

        return str(
            uuid.uuid5(
                uuid.NAMESPACE_URL,
                chunk_id,
            )
        )

    @staticmethod
    def _fingerprint(content):

        return hashlib.sha256(
            content.encode("utf-8")
        ).hexdigest()

    @staticmethod
    def _validate_chunk(chunk):

        if not isinstance(chunk, dict):
            raise ValueError("Every chunk must be a dictionary")

        missing = [
            field for field in REQUIRED_FIELDS
            if field not in chunk
        ]

        if missing:
            raise ValueError(
                f"Chunk is missing required fields: {missing}"
            )

        for field in REQUIRED_FIELDS:

            if not isinstance(chunk[field], str) or not chunk[field].strip():
                raise ValueError(
                    f"Chunk field '{field}' must be a non-empty string"
                )

    @staticmethod
    def _build_payload(chunk):

        payload = {
            field: chunk[field]
            for field in REQUIRED_FIELDS
        }

        for field in ("service_id", "team_id", "version"):
            if field in chunk:
                payload[field] = chunk[field]

        payload["content_fingerprint"] = (
            VectorStore._fingerprint(chunk["content"])
        )

        return payload

    def create_collection(self):

        self._ensure_open()

        collections = self.client.get_collections().collections

        existing_names = {
            collection.name for collection in collections
        }

        if COLLECTION_NAME not in existing_names:

            self.client.create_collection(
                collection_name=COLLECTION_NAME,
                vectors_config=models.VectorParams(
                    size=VECTOR_SIZE,
                    distance=models.Distance.COSINE,
                ),
            )

    def upsert_chunks(self, chunks, embeddings):

        self._ensure_open()

        if len(chunks) != len(embeddings):
            raise ValueError(
                "Number of chunks and embeddings must match"
            )

        points = []
        seen_ids = set()

        for chunk, embedding in zip(chunks, embeddings):

            self._validate_chunk(chunk)

            chunk_id = chunk["chunk_id"]

            if chunk_id in seen_ids:
                raise ValueError(
                    f"Duplicate chunk ID: {chunk_id}"
                )

            seen_ids.add(chunk_id)

            vector = self._validate_vector(
                embedding,
                name="Embedding",
            )

            points.append(
                models.PointStruct(
                    id=self._point_id(chunk_id),
                    vector=vector,
                    payload=self._build_payload(chunk),
                )
            )

        if points:

            self.client.upsert(
                collection_name=COLLECTION_NAME,
                points=points,
                wait=True,
            )

        return len(points)

    def sync_chunks(self, chunks, embedding_model):

        """
        Synchronize the dedicated project collection.

        Unchanged content reuses existing vectors.
        New or changed content receives fresh embeddings.
        Removed project chunks are deleted after successful indexing.

        An empty input is rejected to protect existing records.
        """

        self._ensure_open()

        if not isinstance(chunks, (list, tuple)):
            raise ValueError("Chunks must be a list or tuple")

        if not chunks:
            raise ValueError(
                "Cannot synchronize an empty chunk collection"
            )

        if not hasattr(embedding_model, "encode"):
            raise ValueError("A valid embedding model is required")

        desired = {}

        for chunk in chunks:

            self._validate_chunk(chunk)

            chunk_id = chunk["chunk_id"]

            if chunk_id in desired:
                raise ValueError(
                    f"Duplicate chunk ID: {chunk_id}"
                )

            desired[chunk_id] = chunk

        desired_ids = set(desired)

        # Read existing records.
        existing = {}
        offset = None

        while True:

            records, next_offset = self.client.scroll(
                collection_name=COLLECTION_NAME,
                limit=256,
                offset=offset,
                with_payload=True,
                with_vectors=False,
            )

            for record in records:

                payload = record.payload or {}
                chunk_id = payload.get("chunk_id")

                if chunk_id:
                    existing[chunk_id] = record

            if next_offset is None:
                break

            offset = next_offset

        chunks_to_embed = []
        chunks_to_update = []
        unchanged_count = 0

        # Identify unchanged, changed and new chunks.
        for chunk_id, chunk in desired.items():

            record = existing.get(chunk_id)

            new_fingerprint = self._fingerprint(
                chunk["content"]
            )

            if record is None:
                chunks_to_embed.append(chunk)
                continue

            old_payload = record.payload or {}

            old_fingerprint = old_payload.get(
                "content_fingerprint"
            )

            # Support records created by the older implementation.
            if not old_fingerprint:

                old_content = old_payload.get("content")

                if isinstance(old_content, str):
                    old_fingerprint = self._fingerprint(
                        old_content
                    )

            if old_fingerprint == new_fingerprint:

                unchanged_count += 1

                chunks_to_update.append(
                    (record.id, self._build_payload(chunk))
                )

            else:
                chunks_to_embed.append(chunk)

        # Generate embeddings only for new or changed content.
        if chunks_to_embed:

            embeddings = embedding_model.encode(
                [chunk["content"] for chunk in chunks_to_embed]
            )

            if len(embeddings) != len(chunks_to_embed):
                raise ValueError(
                    "Embedding count does not match changed chunks"
                )

            self.upsert_chunks(
                chunks_to_embed,
                embeddings,
            )

        # Refresh metadata without changing existing vectors.
        for point_id, payload in chunks_to_update:

            self.client.set_payload(
                collection_name=COLLECTION_NAME,
                payload=payload,
                points=[point_id],
                wait=True,
            )

        # Delete stale records after successful indexing.
        stale_point_ids = [
            record.id
            for chunk_id, record in existing.items()
            if chunk_id not in desired_ids
        ]

        if stale_point_ids:

            self.client.delete(
                collection_name=COLLECTION_NAME,
                points_selector=models.PointIdsList(
                    points=stale_point_ids
                ),
                wait=True,
            )

        return {
            "total_chunks": len(chunks),
            "unchanged_reused": unchanged_count,
            "new_or_changed": len(chunks_to_embed),
            "embeddings_generated": len(chunks_to_embed),
            "metadata_refreshed": len(chunks_to_update),
            "stale_deleted": len(stale_point_ids),
        }

    def search(self, query_vector, role, limit=5):

        self._ensure_open()

        role = UserRole(role)

        if (
            isinstance(limit, bool)
            or not isinstance(limit, int)
            or limit <= 0
        ):
            raise ValueError(
                "Search limit must be a positive integer"
            )

        vector = self._validate_vector(
            query_vector,
            name="Query vector",
        )

        allowed_levels = [
            level.value for level in ROLE_ACCESS[role]
        ]

        access_filter = models.Filter(
            must=[
                models.FieldCondition(
                    key="access_level",
                    match=models.MatchAny(
                        any=allowed_levels
                    ),
                )
            ]
        )

        return self.client.query_points(
            collection_name=COLLECTION_NAME,
            query=vector,
            query_filter=access_filter,
            limit=limit,
            with_payload=True,
        ).points

    def close(self):

        if self.closed:
            return

        self.closed = True

        client = self.client
        self.client = None

        if client is not None:
            client.close()


if __name__ == "__main__":

    store = VectorStore()

    try:
        print("QDRANT VECTOR STORE INITIALIZED")
        print(f"Collection: {COLLECTION_NAME}")
        print(f"Vector dimensions: {VECTOR_SIZE}")

    finally:
        store.close()
