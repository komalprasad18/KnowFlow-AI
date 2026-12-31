from pathlib import Path

import pandas as pd


ROOT_DIR = Path(__file__).resolve().parents[1]

EVALUATION_DIR = ROOT_DIR / "data" / "evaluation"

ANSWERS_PATH = EVALUATION_DIR / "answer_results.csv"


def calculate_performance(group):

    latency = group["wall_time_seconds"]

    total_seconds = latency.sum()

    return {
        "total_requests": len(group),
        "mean_latency_seconds": latency.mean(),
        "median_latency_seconds": latency.median(),
        "p95_latency_seconds": latency.quantile(0.95),
        "min_latency_seconds": latency.min(),
        "max_latency_seconds": latency.max(),
        "std_latency_seconds": latency.std(),
        "mean_retrieval_time": group["retrieval_time"].mean(),
        "mean_generation_time": group["generation_time"].mean(),
        "mean_pipeline_time": group["total_time"].mean(),
        "retrieval_timing_count": group["retrieval_time"].count(),
        "generation_timing_count": group["generation_time"].count(),
        "sequential_qps": (
            len(group) / total_seconds
            if total_seconds > 0 else 0
        )
    }


def build_summary(df, group_columns):

    results = []

    for keys, group in df.groupby(group_columns):

        if not isinstance(keys, tuple):
            keys = (keys,)

        result = dict(zip(group_columns, keys))

        result.update(calculate_performance(group))

        results.append(result)

    return pd.DataFrame(results)


def evaluate_performance():

    print("=" * 60)
    print("KNOWFLOW AI - PERFORMANCE EVALUATION")
    print("=" * 60)

    df = pd.read_csv(ANSWERS_PATH)

    if len(df) != 84 or df.duplicated(
        ["question_id", "configuration"]
    ).any():

        raise ValueError("Expected 84 unique answer records.")

    timing_columns = [
        "retrieval_time",
        "generation_time",
        "total_time",
        "wall_time_seconds"
    ]

    for column in timing_columns:

        df[column] = pd.to_numeric(
            df[column],
            errors="coerce"
        )

    if (
        df["wall_time_seconds"].isna().any()
        or (df["wall_time_seconds"] < 0).any()
    ):
        raise ValueError("Invalid response latency values.")

    # Overall configuration performance
    summary = build_summary(
        df,
        ["configuration"]
    )

    # Performance by question category
    category_summary = build_summary(
        df,
        ["configuration", "category"]
    )

    # Answerable questions only
    answerable_df = df[
        df["expected_behavior"] == "answer"
    ]

    answerable_summary = build_summary(
        answerable_df,
        ["configuration"]
    )

    summary.to_csv(
        EVALUATION_DIR / "performance_summary.csv",
        index=False
    )

    category_summary.to_csv(
        EVALUATION_DIR / "performance_by_category.csv",
        index=False
    )

    answerable_summary.to_csv(
        EVALUATION_DIR / "performance_answerable.csv",
        index=False
    )

    display_columns = [
        "configuration",
        "total_requests",
        "mean_latency_seconds",
        "median_latency_seconds",
        "p95_latency_seconds",
        "mean_retrieval_time",
        "mean_generation_time",
        "sequential_qps"
    ]

    print("\nOVERALL PERFORMANCE SUMMARY")
    print("-" * 60)

    print(
        summary[display_columns]
        .round(4)
        .to_string(index=False)
    )

    print("\nANSWERABLE QUESTIONS PERFORMANCE")
    print("-" * 60)

    print(
        answerable_summary[display_columns]
        .round(4)
        .to_string(index=False)
    )

    print("\nPERFORMANCE BY CATEGORY")
    print("-" * 60)

    print(
        category_summary[
            [
                "configuration",
                "category",
                "total_requests",
                "mean_latency_seconds",
                "p95_latency_seconds"
            ]
        ].round(4).to_string(index=False)
    )

    print("\nResults saved successfully.")


if __name__ == "__main__":
    evaluate_performance()