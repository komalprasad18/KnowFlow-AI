from pathlib import Path

from sentence_transformers import CrossEncoder

from retrieval.hybrid_search import HybridRetriever

BASE_DIR = Path(__file__).resolve().parent.parent

MODEL_NAME = "cross-encoder/ms-marco-MiniLM-L6-v2"
MODEL_CACHE = BASE_DIR / "storage" / "models"


class Reranker:

    def __init__(self):

        self.model = CrossEncoder(
            MODEL_NAME,
            device="cpu",
            max_length=512,
            cache_folder=str(MODEL_CACHE)
        )

    def rerank(
        self,
        query,
        chunks,
        top_k=5,
        user_role="employee"
    ):

        if not chunks:
            return []

        # Verify candidate permissions
        for chunk in chunks:

            if user_role not in chunk["allowed_roles"]:
                raise PermissionError("Unauthorized chunk detected")

        # Create query-document pairs
        pairs = [
            (
                query,
                f"Policy: {chunk['policy_id']}\n"
                f"Category: {chunk['category']}\n"
                f"{chunk['text']}"
            )
            for chunk in chunks
        ]

        # Calculate relevance scores
        scores = self.model.predict(
            pairs,
            batch_size=8,
            show_progress_bar=False
        )

        results = []

        for rank, (chunk, score) in enumerate(
            zip(chunks, scores),
            start=1
        ):

            results.append({
                **chunk,
                "rrf_rank": rank,
                "rerank_score": float(score),
                "score": float(score)
            })

        # Sort by cross-encoder relevance
        results.sort(
            key=lambda item: (
                -item["rerank_score"],
                item["rrf_rank"]
            )
        )

        return results[:top_k]


if __name__ == "__main__":

    reranker = Reranker()
    retriever = HybridRetriever()

    try:

        print("=" * 60)
        print("KNOWFLOW AI - CROSS-ENCODER RERANKING")
        print("=" * 60)

        while True:

            query = input("\nEnter your question: ").strip()

            if query.lower() == "exit":
                break

            if not query:
                continue

            # Hybrid retrieval
            candidates = retriever.search(
                query=query,
                user_role="employee",
                top_k=10,
                candidate_k=10
            )

            # Rerank retrieved candidates
            results = reranker.rerank(
                query=query,
                chunks=candidates,
                top_k=5,
                user_role="employee"
            )

            print("\nHybrid candidates:", len(candidates))
            print("Final chunks:", len(results))

            for rank, result in enumerate(results, start=1):

                print("\n" + "-" * 60)

                print("Final Rank:", rank)
                print("Original RRF Rank:", result["rrf_rank"])
                print("Chunk ID:", result["chunk_id"])
                print("Section:", result["section_title"])
                print("Version:", result["version"])
                print("RRF Score:", round(result["rrf_score"], 6))
                print("Rerank Score:", round(result["rerank_score"], 4))

                print("\nText Preview:")
                print(result["text"][:300])

    finally:
        retriever.close()