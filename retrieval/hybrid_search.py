from retrieval.dense_search import DenseRetriever
from retrieval.sparse_search import SparseRetriever


def reciprocal_rank_fusion(dense_results, sparse_results, k=60):

    fused = {}

    rankings = [
        ("dense", dense_results),
        ("sparse", sparse_results)
    ]

    for method, results in rankings:

        for rank, chunk in enumerate(results, start=1):

            chunk_id = chunk["chunk_id"]

            if chunk_id not in fused:

                fused[chunk_id] = {
                    **chunk,
                    "dense_rank": None,
                    "sparse_rank": None,
                    "dense_score": None,
                    "sparse_score": None,
                    "rrf_score": 0.0
                }

            fused[chunk_id]["rrf_score"] += 1 / (k + rank)

            fused[chunk_id][f"{method}_rank"] = rank

            fused[chunk_id][f"{method}_score"] = chunk["score"]

    results = list(fused.values())

    for result in results:

        result["score"] = result["rrf_score"]

    results.sort(
        key=lambda item: (
            -item["rrf_score"],
            item["chunk_id"]
        )
    )

    return results


class HybridRetriever:

    def __init__(self):

        self.sparse_retriever = SparseRetriever()
        self.dense_retriever = DenseRetriever()

    def search(
        self,
        query,
        user_role="employee",
        top_k=10,
        candidate_k=10,
        allowed_chunk_ids=None
    ):

        # Dense retrieval
        dense_results = self.dense_retriever.search(
            query=query,
            user_role=user_role,
            top_k=candidate_k,
            allowed_chunk_ids=allowed_chunk_ids
        )

        # Sparse retrieval
        sparse_results = self.sparse_retriever.search(
            query=query,
            user_role=user_role,
            top_k=candidate_k,
            allowed_chunk_ids=allowed_chunk_ids
        )

        # Reciprocal Rank Fusion
        fused_results = reciprocal_rank_fusion(
            dense_results,
            sparse_results
        )

        return fused_results[:top_k]

    def close(self):

        self.dense_retriever.close()


if __name__ == "__main__":

    retriever = HybridRetriever()

    try:

        print("=" * 60)
        print("KNOWFLOW AI - HYBRID RETRIEVAL")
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
                top_k=5,
                candidate_k=10
            )

            print("\nRetrieved chunks:", len(results))

            for rank, result in enumerate(results, start=1):

                print("\n" + "-" * 60)

                print("Rank:", rank)
                print("Chunk ID:", result["chunk_id"])
                print("Section:", result["section_title"])
                print("Version:", result["version"])
                print("Dense Rank:", result["dense_rank"])
                print("Sparse Rank:", result["sparse_rank"])
                print("RRF Score:", round(result["rrf_score"], 6))

                print("\nText Preview:")
                print(result["text"][:300])

    finally:

        retriever.close()