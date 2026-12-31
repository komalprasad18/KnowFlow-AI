import argparse
import csv
import hashlib
import os
import time

from datetime import date
from pathlib import Path

import pandas as pd

from intelligence.rag_pipeline import RAGPipeline

from intelligence.answer_generator import (
    AnswerGenerationError
)

from intelligence.evidence_validator import (
    INSUFFICIENT_EVIDENCE
)

from evaluation.answer_metrics import (
    calculate_citation_metrics
)

from evaluation.retrieval_metrics import (
    parse_evidence_groups
)


ROOT = Path(__file__).resolve().parents[1]

BASE = ROOT / "data" / "evaluation"

BENCHMARK = BASE / "knowflow_test_benchmark.csv"


def get_output_directory():

    digest = hashlib.sha256()

    files = [

        BENCHMARK,

        ROOT / "data" / "processed" / "chunks.json",

        Path(__file__),

        *sorted(
            (ROOT / "intelligence").glob("*.py")
        ),

        *sorted(
            (ROOT / "retrieval").glob("*.py")
        )
    ]

    for file in files:

        digest.update(file.read_bytes())

    digest.update(
        os.getenv("GEMINI_MODEL", "default").encode()
    )

    run_id = digest.hexdigest()[:12]

    return (
        BASE
        / "runs"
        / f"main-{date.today()}-{run_id}"
    )


def evaluate(limit=None):

    directory = get_output_directory()

    directory.mkdir(
        parents=True,
        exist_ok=True
    )

    output = directory / "responses.csv"

    print("=" * 65)
    print("KNOWFLOW AI - MAIN PIPELINE EVALUATION")
    print("=" * 65)

    print("Output directory:", directory)

    with BENCHMARK.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        questions = list(
            csv.DictReader(file)
        )

    ids = {
        row["question_id"]
        for row in questions
    }

    if not questions or len(ids) != len(questions):

        raise ValueError(
            "Invalid benchmark question IDs."
        )

    saved = []

    if output.exists():

        with output.open(
            encoding="utf-8-sig",
            newline=""
        ) as file:

            saved = list(
                csv.DictReader(file)
            )

    completed = {
        row["question_id"]
        for row in saved
    }

    if (
        len(completed) != len(saved)
        or not completed <= ids
    ):

        raise ValueError(
            "Invalid evaluation checkpoint."
        )

    pending = [

        row for row in questions

        if row["question_id"] not in completed
    ]

    print("Total questions:", len(questions))
    print("Completed:", len(completed))
    print("Remaining:", len(pending))

    pipeline = RAGPipeline()

    try:

        for row in pending[:limit]:

            question_id = row["question_id"]

            print("-" * 65)

            print(question_id, row["question"])

            start = time.perf_counter()

            try:

                result = pipeline.ask(

                    row["question"],

                    configuration="C",

                    user_role=row["user_role"],

                    top_k=5
                )

                answer = result["answer"].strip()

                if (
                    not answer
                    or answer.lower().startswith((
                        "the answer generation service",
                        "the answer service"
                    ))
                ):

                    raise AnswerGenerationError(
                        "Service unavailable"
                    )

            except Exception as exc:

                with (
                    directory / "failures.csv"
                ).open(
                    "a",
                    newline="",
                    encoding="utf-8"
                ) as file:

                    csv.writer(file).writerow([
                        question_id,
                        type(exc).__name__,
                        getattr(exc, "status_code", ""),
                        time.perf_counter() - start
                    ])

                print("Failed question:", question_id)

                print("Previous results preserved.")

                raise

            evidence = parse_evidence_groups(
                row["evidence_groups"]
            )

            metrics = calculate_citation_metrics(

                answer,

                result["sources"],

                evidence,

                row["expected_behavior"]
            )

            abstained = (
                answer == INSUFFICIENT_EVIDENCE
                or result["resolution_status"] in (
                    "coverage_gap",
                    "missing_exit_terms",
                    "access_denied",
                    "unresolved_overlap"
                )
            )

            saved.append({

                **row,

                "answer": answer,

                "method": result["answer_method"],

                "status": result["resolution_status"],

                "abstained": abstained,

                "retrieval_seconds": (
                    result["retrieval_time"] / 1000
                ),

                "generation_seconds": (
                    result["generation_time"] / 1000
                ),

                "seconds": result["total_time"] / 1000,

                **metrics
            })

            temporary = output.with_suffix(".tmp")

            pd.DataFrame(saved).to_csv(
                temporary,
                index=False
            )

            temporary.replace(output)

            print("Answer:", answer)

            print(
                "Method:",
                result["answer_method"]
            )

            print(
                "Response time:",
                round(result["total_time"] / 1000, 3),
                "seconds"
            )

            print(
                "Progress:",
                len(saved),
                "/",
                len(questions)
            )

    finally:

        pipeline.close()

    if len(saved) != len(questions):

        print("\nPartial evaluation completed.")
        print("Run again to continue.")

        return

    df = pd.read_csv(output)

    print("\n" + "=" * 65)
    print("EVALUATION SUMMARY")
    print("=" * 65)

    summary = df.groupby("category")[
        [
            "seconds",
            "citation_coverage",
            "abstained"
        ]
    ].mean()

    print(summary)

    summary.to_csv(
        directory / "category_summary.csv"
    )

    print("\nAnswer methods:")

    print(df["method"].value_counts())

    print(
        "\nMean latency:",
        round(df["seconds"].mean(), 3)
    )

    print(
        "Median latency:",
        round(df["seconds"].median(), 3)
    )

    print(
        "P95 latency:",
        round(df["seconds"].quantile(0.95), 3)
    )

    print(
        "Citation coverage:",
        round(df["citation_coverage"].mean(), 4)
    )

    print("\nResults saved to:", output)


if __name__ == "__main__":

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--limit",
        type=int,
        help="Maximum new questions to evaluate"
    )

    args = parser.parse_args()

    evaluate(args.limit)