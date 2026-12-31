from pathlib import Path

import pandas as pd

from intelligence.rag_pipeline import RAGPipeline
from evaluation.retrieval_metrics import (
    parse_evidence_groups,
    calculate_metrics
)


ROOT_DIR = Path(__file__).resolve().parents[1]

EVALUATION_DIR = ROOT_DIR / "data" / "evaluation"

BENCHMARK_PATH = EVALUATION_DIR / "knowflow_test_benchmark.csv"

CONFIGURATIONS = ["A", "B", "C"]

K_VALUES = [3, 5, 10]


def extract_record_ids(chunks):

    record_ids = []

    for chunk in chunks:

        metadata = chunk.get("metadata") or {}

        record_id = (
            chunk.get("record_id")
            or metadata.get("record_id")
        )

        section_number = (
            chunk.get("section_number")
            or metadata.get("section_number")
        )

        if not record_id or section_number is None:
            raise ValueError(
                f"Missing evidence metadata: {list(chunk.keys())}"
            )

        section_number = str(section_number).strip()

        if section_number.startswith("s"):
            section_number = section_number[1:]

        evidence_id = f"{record_id}-s{section_number}"

        record_ids.append(evidence_id)

    return record_ids


def evaluate_retrieval():

    print("=" * 60)
    print("KNOWFLOW AI - RETRIEVAL EVALUATION")
    print("=" * 60)

    benchmark = pd.read_csv(BENCHMARK_PATH).fillna("")

    benchmark = benchmark[
        benchmark["expected_behavior"] == "answer"
    ]

    print("Answerable questions:", len(benchmark))
    print("Configurations:", CONFIGURATIONS)
    print("K values:", K_VALUES)

    pipeline = RAGPipeline()

    results = []

    for configuration in CONFIGURATIONS:

        print(f"\nEvaluating Configuration {configuration}")

        for _, row in benchmark.iterrows():

            evidence_groups = parse_evidence_groups(
                row["evidence_groups"]
            )

            retrieval = pipeline.retrieve_details(
                question=row["question"],
                configuration=configuration,
                user_role=row["user_role"],
                top_k=max(K_VALUES)
            )

            chunks = retrieval["chunks"]

            retrieved_ids = extract_record_ids(chunks)

            for k in K_VALUES:

                metrics = calculate_metrics(
                    retrieved_ids,
                    evidence_groups,
                    k=k
                )

                results.append({
                    "question_id": row["question_id"],
                    "category": row["category"],
                    "configuration": configuration,
                    "question": row["question"],
                    "k": k,
                    "expected_evidence": row["evidence_groups"],
                    "retrieved_ids": ";".join(retrieved_ids[:k]),
                    "retrieval_status": retrieval["status"],
                    **metrics
                })

            print(
                f"{row['question_id']} | "
                f"Retrieved: {len(retrieved_ids)}"
            )

    results_df = pd.DataFrame(results)

    metric_columns = [
        "precision",
        "recall",
        "hit_rate",
        "mrr",
        "ndcg",
        "complete_evidence"
    ]

    summary = (
        results_df
        .groupby(["configuration", "k"])[metric_columns]
        .mean()
        .reset_index()
    )

    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)

    results_df.to_csv(
        EVALUATION_DIR / "retrieval_results.csv",
        index=False
    )

    summary.to_csv(
        EVALUATION_DIR / "retrieval_summary.csv",
        index=False
    )

    print("\n" + "=" * 60)
    print("RETRIEVAL EVALUATION SUMMARY")
    print("=" * 60)

    print(summary.round(4).to_string(index=False))

    print("\nTotal evaluation records:", len(results_df))
    print("Results saved successfully.")


if __name__ == "__main__":
    evaluate_retrieval()