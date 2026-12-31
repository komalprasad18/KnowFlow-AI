import csv
import json
import time

from datetime import datetime
from pathlib import Path
from unittest.mock import patch

import pandas as pd

from intelligence.rag_pipeline import RAGPipeline

from intelligence.answer_generator import (
    AnswerGenerationError
)

from intelligence.evidence_validator import (
    INSUFFICIENT_EVIDENCE
)

from intelligence.resilience import TemporaryFailure


# =========================================================
# CONFIGURATION
# =========================================================

ROOT_DIR = Path(__file__).resolve().parents[1]

EVALUATION_DIR = ROOT_DIR / "data" / "evaluation"

BENCHMARK_PATH = (
    EVALUATION_DIR / "knowflow_test_benchmark.csv"
)

OUTPUT_PATH = (
    EVALUATION_DIR / "generation_audit.csv"
)


# =========================================================
# SAVE CHECKPOINT
# =========================================================

def save_results(results):

    temporary = OUTPUT_PATH.with_suffix(".tmp")

    pd.DataFrame(results).to_csv(
        temporary,
        index=False
    )

    temporary.replace(OUTPUT_PATH)


# =========================================================
# GENERATION AUDIT
# =========================================================

def audit():

    print("=" * 70)
    print("KNOWFLOW AI - END-TO-END RAG AUDIT")
    print("=" * 70)

    with BENCHMARK_PATH.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        questions = list(
            csv.DictReader(file)
        )

    print("Total questions:", len(questions))

    print("Topic-specific extraction: DISABLED")

    print("Hybrid retrieval: ENABLED")

    print("Gemini generation: ENABLED")

    print("Evidence validation: ENABLED")

    print("RBAC: ENABLED")

    pipeline = RAGPipeline()

    results = []

    completed = set()

    # Resume completed requests from the current audit.

    if OUTPUT_PATH.exists():

        previous = pd.read_csv(
            OUTPUT_PATH
        ).fillna("")

        for row in previous.to_dict("records"):

            if row["status"] in {
                "ANSWERED",
                "PARTIAL",
                "ABSTAINED",
                "EXCERPT"
            }:

                results.append(row)

                completed.add(
                    row["question_id"]
                )

    print("Previously completed:", len(completed))

    try:

        with patch(
            "intelligence.rag_pipeline.matching_sections",
            return_value=[]
        ):

            for row in questions:

                question_id = row["question_id"]

                if question_id in completed:
                    continue

                question = row["question"]

                print("\n" + "-" * 70)

                print("Question ID:", question_id)

                print("Question:", question)

                print("Category:", row["category"])

                print("-" * 70)

                start = time.perf_counter()

                answer = ""

                status = ""

                error = ""

                sources = []

                retrieval_time = None

                generation_time = None

                resolution_status = ""

                try:

                    response = pipeline.ask(

                        question=question,

                        configuration="C",

                        user_role=row["user_role"],

                        top_k=5
                    )

                    answer = response["answer"]

                    sources = response.get(
                        "sources",
                        []
                    )

                    resolution_status = response.get(
                        "resolution_status",
                        ""
                    )

                    retrieval_time = (
                        response["retrieval_time"] / 1000
                    )

                    generation_time = (
                        response["generation_time"] / 1000
                    )

                    if answer == INSUFFICIENT_EVIDENCE:

                        status = "ABSTAINED"

                    elif answer.startswith(
                        "Partial answer"
                    ):

                        status = "PARTIAL"

                    elif answer.startswith(
                        "Policy excerpts only"
                    ):

                        status = "EXCERPT"

                    elif resolution_status in {

                        "clarification",

                        "access_denied",

                        "coverage_gap",

                        "unresolved_overlap",

                        "missing_exit_terms"
                    }:

                        status = "REVIEW"

                    else:

                        status = "ANSWERED"

                except TemporaryFailure as exc:

                    status = "PROVIDER_ERROR"

                    error = str(exc.status)

                except AnswerGenerationError as exc:

                    status = "GENERATION_ERROR"

                    error = str(exc)

                except Exception as exc:

                    status = "PIPELINE_ERROR"

                    error = type(exc).__name__

                elapsed = time.perf_counter() - start

                retrieved_ids = [

                    source.get("chunk_id", "")

                    for source in sources
                ]

                source_details = [

                    {

                        "chunk_id": source.get("chunk_id"),

                        "section_title": source.get(
                            "section_title"
                        ),

                        "record_id": source.get(
                            "record_id"
                        )
                    }

                    for source in sources
                ]

                result = {

                    "question_id": question_id,

                    "category": row["category"],

                    "question": question,

                    "expected_behavior": (
                        row["expected_behavior"]
                    ),

                    "reference_answer": (
                        row["reference_answer"]
                    ),

                    "generated_answer": answer,

                    "status": status,

                    "resolution_status": resolution_status,

                    "retrieved_ids": ";".join(
                        retrieved_ids
                    ),

                    "sources": json.dumps(
                        source_details,
                        ensure_ascii=False
                    ),

                    "retrieval_seconds": retrieval_time,

                    "generation_seconds": generation_time,

                    "total_seconds": round(
                        elapsed,
                        4
                    ),

                    "error": error,

                    "timestamp": (
                        datetime.now().isoformat()
                    )
                }

                results.append(result)

                save_results(results)

                print("Status:", status)

                print(
                    "Expected answer:",
                    row["reference_answer"]
                )

                print("Generated answer:", answer)

                print("Retrieved IDs:", retrieved_ids)

                print(
                    "Total time:",
                    round(elapsed, 3),
                    "seconds"
                )

                if error:

                    print("Error:", error)

                print(
                    "Progress:",
                    len(results),
                    "/",
                    len(questions)
                )

                # Stop on quota exhaustion.

                if (
                    status == "GENERATION_ERROR"
                    and "request limit" in error.lower()
                ):

                    print(
                        "API quota reached. "
                        "Saved previous results."
                    )

                    break

                time.sleep(1)

    finally:

        pipeline.close()


    # =====================================================
    # SUMMARY
    # =====================================================

    if not results:

        print("No results available.")

        return

    df = pd.DataFrame(results)

    print("\n" + "=" * 70)

    print("GENERATION AUDIT SUMMARY")

    print("=" * 70)

    print(
        "\nResponse status distribution:"
    )

    print(
        df["status"].value_counts()
    )

    print(
        "\nCategory-wise response distribution:"
    )

    print(

        pd.crosstab(

            df["category"],

            df["status"]
        )
    )

    successful = df[

        df["status"].isin([

            "ANSWERED",

            "PARTIAL",

            "ABSTAINED",

            "EXCERPT"
        ])
    ]

    if not successful.empty:

        print(
            "\nAverage latency:",
            round(
                successful["total_seconds"].mean(),
                3
            ),
            "seconds"
        )

        print(
            "Median latency:",
            round(
                successful["total_seconds"].median(),
                3
            ),
            "seconds"
        )

        print(
            "P95 latency:",
            round(
                successful["total_seconds"].quantile(
                    0.95
                ),
                3
            ),
            "seconds"
        )

    print(
        "\nResults saved to:",
        OUTPUT_PATH
    )

    print("=" * 70)


if __name__ == "__main__":

    audit()