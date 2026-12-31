import csv

from pathlib import Path

from unittest.mock import patch

from intelligence.rag_pipeline import RAGPipeline

from evaluation.retrieval_metrics import (
    parse_evidence_groups
)


# =========================================================
# CONFIGURATION
# =========================================================

ROOT_DIR = Path(__file__).resolve().parents[1]

EVALUATION_DIR = ROOT_DIR / "data" / "evaluation"

BENCHMARK_PATH = (
    EVALUATION_DIR / "knowflow_test_benchmark.csv"
)

OUTPUT_PATH = (
    EVALUATION_DIR / "retrieval_audit.csv"
)

TOP_K = 5


# =========================================================
# RETRIEVAL AUDIT
# =========================================================

def audit():

    print("=" * 70)
    print("KNOWFLOW AI - GENERAL RAG RETRIEVAL AUDIT")
    print("=" * 70)

    with BENCHMARK_PATH.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        tests = list(
            csv.DictReader(file)
        )

    print("Total benchmark questions:", len(tests))

    print("Top K:", TOP_K)

    print("Topic-specific extraction: DISABLED")

    print("Gemini generation: DISABLED")

    print("Hybrid retrieval: ENABLED")

    print("Temporal filtering: ENABLED")

    print("RBAC: ENABLED")

    pipeline = RAGPipeline()

    passed = 0
    total = 0

    failed_questions = []

    try:

        # Temporarily disable direct topic extraction.
        # This does not modify the original application.

        with patch(
            "intelligence.rag_pipeline.matching_sections",
            return_value=[]
        ), OUTPUT_PATH.open(
            "w",
            encoding="utf-8-sig",
            newline=""
        ) as file:

            writer = csv.writer(file)

            writer.writerow([

                "question_id",

                "question",

                "category",

                "retrieval_status",

                "expected_evidence",

                "missing_evidence",

                "result",

                "rank",

                "chunk_id",

                "rerank_score",

                "section_title",

                "text"
            ])

            for row in tests:

                question = row["question"]

                question_id = row["question_id"]

                role = row["user_role"]

                print("\n" + "-" * 70)

                print("Question ID:", question_id)

                print("Question:", question)

                print("Category:", row["category"])

                print("-" * 70)

                result = pipeline.retrieve_details(

                    question=question,

                    configuration="C",

                    user_role=role,

                    top_k=TOP_K
                )

                chunks = result["chunks"]

                # Verify authorization.

                if not pipeline.access_controller.verify_chunks(
                    chunks,
                    role
                ):

                    raise PermissionError(
                        "Unauthorized retrieval detected."
                    )

                retrieved_ids = {

                    chunk["chunk_id"]

                    for chunk in chunks
                }

                expected_groups = parse_evidence_groups(
                    row["evidence_groups"]
                )

                missing_groups = [

                    "|".join(sorted(group))

                    for group in expected_groups

                    if not group.intersection(
                        retrieved_ids
                    )
                ]

                status = "REVIEW"

                if (

                    row["expected_behavior"] == "answer"

                    and expected_groups
                ):

                    total += 1

                    if not missing_groups:

                        passed += 1

                        status = "FOUND"

                    else:

                        status = "MISS"

                        failed_questions.append(
                            question_id
                        )

                print(
                    "Retrieval status:",
                    result["status"]
                )

                print(
                    "Expected evidence:",
                    row["evidence_groups"] or "None"
                )

                print(
                    "Retrieved chunks:",
                    len(chunks)
                )

                print(
                    "Evidence result:",
                    status
                )

                if missing_groups:

                    print(
                        "Missing evidence:",
                        "; ".join(missing_groups)
                    )

                print("\nRetrieved documents:")

                for rank, chunk in enumerate(
                    chunks or [{}],
                    start=1
                ):

                    chunk_id = chunk.get(
                        "chunk_id",
                        ""
                    )

                    title = chunk.get(
                        "section_title",
                        ""
                    )

                    score = chunk.get(
                        "rerank_score",
                        ""
                    )

                    if chunk:

                        print(
                            f"\nRank {rank}"
                        )

                        print(
                            "Chunk ID:",
                            chunk_id
                        )

                        print(
                            "Section:",
                            title
                        )

                        print(
                            "Rerank score:",
                            score
                        )

                    writer.writerow([

                        question_id,

                        question,

                        row["category"],

                        result["status"],

                        row["evidence_groups"],

                        ";".join(missing_groups),

                        status,

                        rank if chunk else "",

                        chunk_id,

                        score,

                        title,

                        chunk.get("text", "")
                    ])

    finally:

        pipeline.close()


    # =====================================================
    # FINAL SUMMARY
    # =====================================================

    print("\n" + "=" * 70)

    print("RETRIEVAL AUDIT SUMMARY")

    print("=" * 70)

    print("Total benchmark questions:", len(tests))

    print("Answerable questions:", total)

    print("Complete evidence found:", passed)

    print("Missing evidence:", total - passed)

    if total:

        print(
            "Complete evidence rate:",
            f"{passed / total * 100:.2f}%"
        )

    print(
        "Failed question IDs:",
        failed_questions
    )

    print(
        "Results saved to:",
        OUTPUT_PATH
    )

    print("=" * 70)


if __name__ == "__main__":

    audit()