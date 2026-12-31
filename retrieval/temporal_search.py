from intelligence.query_analyzer import analyze_query
from intelligence.temporal_engine import TemporalEngine

from retrieval.hybrid_search import HybridRetriever
from retrieval.reranker import Reranker


if __name__ == "__main__":

    temporal_engine = TemporalEngine()
    reranker = Reranker()
    retriever = HybridRetriever()

    user_role = "employee"

    try:

        print("=" * 60)
        print("KNOWFLOW AI - TEMPORAL RETRIEVAL")
        print("=" * 60)

        while True:

            question = input("\nEnter your question: ").strip()

            if question.lower() == "exit":
                break

            if not question:
                continue

            # Analyze query
            analysis = analyze_query(question)

            # Select applicable chunks
            eligible_ids = temporal_engine.get_eligible_ids(
                analysis,
                user_role=user_role
            )

            print("Intent:", analysis["intent"])
            print("Eligible chunks:", len(eligible_ids))

            if not eligible_ids:

                print("No applicable policy evidence found.")
                continue

            # Hybrid retrieval with temporal filtering
            candidates = retriever.search(
                query=question,
                user_role=user_role,
                top_k=10,
                candidate_k=10,
                allowed_chunk_ids=eligible_ids
            )

            # Cross-encoder reranking
            results = reranker.rerank(
                query=question,
                chunks=candidates,
                top_k=5,
                user_role=user_role
            )

            for rank, chunk in enumerate(results, start=1):

                print("\n" + "-" * 60)
                print("Rank:", rank)
                print("Chunk ID:", chunk["chunk_id"])
                print("Section:", chunk["section_title"])
                print("Policy Version:", chunk["version"])
                print("Status:", chunk["status"])
                print("Valid From:", chunk["valid_from"])
                print("Valid To:", chunk["valid_to"])
                print("Score:", round(chunk["rerank_score"], 4))

    finally:
        retriever.close()