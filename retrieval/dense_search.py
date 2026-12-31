from qdrant_client import models

from ingestion.embeddings import EmbeddingModel, MODEL_NAME
from database.vector_store import get_client, COLLECTION_NAME

VALID_ROLES = {
    "employee",
    "hr_officer",
    "finance_officer"
}


class DenseRetriever:

    def __init__(self):

        self.embedding_model = EmbeddingModel()
        self.client = get_client()

    def search(
        self,
        query,
        user_role="employee",
        top_k=5,
        allowed_chunk_ids=None
    ):

        if user_role not in VALID_ROLES:
            raise PermissionError("Invalid user role")

        if not query.strip():
            return []

        allowed_ids = (
            set(allowed_chunk_ids)
            if allowed_chunk_ids is not None
            else None
        )

        if allowed_ids is not None and not allowed_ids:
            return []

        conditions = [
            models.FieldCondition(
                key="allowed_roles",
                match=models.MatchValue(value=user_role)
            ),
            models.FieldCondition(
                key="embedding_model",
                match=models.MatchValue(value=MODEL_NAME)
            )
        ]

        # Temporal filtering
        if allowed_ids is not None:

            conditions.append(
                models.FieldCondition(
                    key="chunk_id",
                    match=models.MatchAny(
                        any=sorted(allowed_ids)
                    )
                )
            )

        query_vector = self.embedding_model.embed_query(query)

        response = self.client.query_points(
            collection_name=COLLECTION_NAME,
            query=query_vector.tolist(),
            query_filter=models.Filter(must=conditions),
            limit=top_k,
            with_payload=True
        )

        results = []

        for point in response.points:

            payload = point.payload or {}

            roles = payload.get("allowed_roles", [])

            if not isinstance(roles, list) or user_role not in roles:
                continue

            if (
                allowed_ids is not None
                and payload.get("chunk_id") not in allowed_ids
            ):
                continue

            results.append({
                **payload,
                "score": float(point.score)
            })

        return results

    def close(self):

        self.client.close()


if __name__ == "__main__":

    retriever = DenseRetriever()

    try:

        print("=" * 60)
        print("KNOWFLOW AI - DENSE RETRIEVAL")
        print("=" * 60)

        while True:

            query = input("\nEnter your question: ").strip()

            if query.lower() == "exit":
                break

            if not query:
                continue

            results = retriever.search(
                query=query,
                user_role="employee",
                top_k=5
            )

            print("\nRetrieved chunks:", len(results))

            for rank, result in enumerate(results, start=1):

                print("\n" + "-" * 60)
                print("Rank:", rank)
                print("Chunk ID:", result["chunk_id"])
                print("Section:", result["section_title"])
                print("Version:", result["version"])
                print("Status:", result["status"])
                print("Score:", round(result["score"], 4))
                print("Page:", result["page_number"])
                print("Source:", result["source_file"])

                print("\nText Preview:")
                print(result["text"][:400])

    finally:

        retriever.close()