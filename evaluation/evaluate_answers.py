import json
import time
from pathlib import Path

import pandas as pd

from intelligence.rag_pipeline import RAGPipeline


ROOT_DIR = Path(__file__).resolve().parents[1]

EVALUATION_DIR = ROOT_DIR / "data" / "evaluation"

BENCHMARK_PATH = EVALUATION_DIR / "knowflow_test_benchmark.csv"

RESULTS_PATH = EVALUATION_DIR / "answer_results.csv"

CONFIGURATIONS = ["A", "B", "C"]

TOP_K = 5


def evaluate_answers():

    print("=" * 60)
    print("KNOWFLOW AI - ANSWER GENERATION EVALUATION")
    print("=" * 60)

    benchmark = pd.read_csv(BENCHMARK_PATH).fillna("")

    pipeline = RAGPipeline()

    results = []

    completed = set()

    # Resume evaluation if previously interrupted
    if RESULTS_PATH.exists():

        existing = pd.read_csv(RESULTS_PATH).fillna("")

        results = existing.to_dict("records")

        completed = set(zip(
            existing["question_id"],
            existing["configuration"]
        ))

        print("Previously completed:", len(completed))

    for configuration in CONFIGURATIONS:

        print(f"\nEvaluating Configuration {configuration}")

        for _, row in benchmark.iterrows():

            question_id = row["question_id"]

            if (question_id, configuration) in completed:
                continue

            start_time = time.perf_counter()

            response = pipeline.ask(
                question=row["question"],
                configuration=configuration,
                user_role=row["user_role"],
                top_k=TOP_K
            )

            wall_time = time.perf_counter() - start_time

            results.append({
                "question_id": question_id,
                "configuration": configuration,
                "category": row["category"],
                "question": row["question"],
                "expected_behavior": row["expected_behavior"],
                "reference_answer": row["reference_answer"],
                "generated_answer": response["answer"],
                "evidence_groups": row["evidence_groups"],
                "as_of_dates": row["as_of_dates"],
                "allow_revision": row["allow_revision"],
                "sources": json.dumps(
                    response.get("sources", []),
                    ensure_ascii=False,
                    default=str
                ),
                "resolution_status": response.get(
                    "resolution_status", ""
                ),
                "retrieval_time": response.get("retrieval_time"),
                "generation_time": response.get("generation_time"),
                "total_time": response.get("total_time"),
                "wall_time_seconds": wall_time
            })

            completed.add((question_id, configuration))

            # Save after every question
            pd.DataFrame(results).to_csv(
                RESULTS_PATH,
                index=False
            )

            print(
                f"{question_id} | "
                f"Completed | "
                f"{wall_time:.2f}s"
            )

    print("\n" + "=" * 60)
    print("ANSWER GENERATION EVALUATION SUMMARY")
    print("=" * 60)

    print("Total questions:", len(benchmark))
    print("Configurations:", len(CONFIGURATIONS))
    print("Total generated answers:", len(results))
    print("Results saved to:", RESULTS_PATH)


if __name__ == "__main__":
    evaluate_answers()