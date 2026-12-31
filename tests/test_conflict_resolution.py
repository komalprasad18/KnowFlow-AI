from intelligence.query_analyzer import analyze_query
from intelligence.temporal_engine import TemporalEngine
from intelligence.conflict_engine import ConflictEngine

from retrieval.hybrid_search import HybridRetriever
from retrieval.reranker import Reranker


def main():

    temporal_engine = TemporalEngine()
    conflict_engine = ConflictEngine()

    reranker = Reranker()
    retriever = HybridRetriever()

    user_role = "employee"

    try:

        print("=" * 60)
        print("KNOWFLOW AI - CONFLICT RESOLUTION")
        print("=" * 60)

        while True:

            question = input("\nEnter your question: ").strip()

            if question.lower() == "exit":
                break

            if not question:
                continue

            analysis = analyze_query(question)

            eligible = temporal_engine.select(
                analysis=analysis,
                user_role=user_role
            )

            eligible_ids = [
                chunk["chunk_id"]
                for chunk in eligible
            ]

            candidates = retriever.search(
                query=question,
                user_role=user_role,
                top_k=20,
                candidate_k=15,
                allowed_chunk_ids=eligible_ids
            )

            ranked = reranker.rerank(
                query=question,
                chunks=candidates,
                top_k=20,
                user_role=user_role
            )

            resolution = conflict_engine.resolve(
                analysis=analysis,
                candidates=ranked,
                eligible_chunks=eligible,
                top_k=5
            )

            print("\nIntent:", analysis["intent"])
            print("Eligible chunks:", len(eligible))
            print("Resolution status:", resolution["status"])
            print("Conflicts:", resolution["conflicts"])
            print("Missing versions:", resolution["missing_records"])

            print("\nSelected evidence:")

            for i, chunk in enumerate(
                resolution["chunks"],
                start=1
            ):

                print(
                    i,
                    chunk["chunk_id"],
                    "|",
                    chunk["record_id"],
                    "|",
                    chunk["chunk_type"]
                )

    finally:

        retriever.close()


if __name__ == "__main__":

    main()