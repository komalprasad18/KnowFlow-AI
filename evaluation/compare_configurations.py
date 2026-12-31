from pathlib import Path

import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt


ROOT_DIR = Path(__file__).resolve().parents[1]

EVALUATION_DIR = ROOT_DIR / "data" / "evaluation"

FIGURES_DIR = EVALUATION_DIR / "figures"

CONFIGURATIONS = ["A", "B", "C"]

TOP_K = 5


def read_summary(filename, columns, k=None):

    df = pd.read_csv(EVALUATION_DIR / filename)

    if k is not None:
        df = df[df["k"] == k]

    if (
        len(df) != len(CONFIGURATIONS)
        or set(df["configuration"]) != set(CONFIGURATIONS)
    ):
        raise ValueError(f"Incomplete summary: {filename}")

    df = df.set_index("configuration")

    df = df.loc[CONFIGURATIONS, columns]

    return df.apply(pd.to_numeric, errors="coerce")


def plot_scores(df, metrics, title, filename):

    available = {
        column: label
        for column, label in metrics.items()
        if df[column].notna().all()
    }

    if not available:
        print(f"Skipping unavailable chart: {title}")
        return

    data = df[list(available)].rename(columns=available)

    ax = data.plot(
        kind="bar",
        figsize=(10, 6),
        width=0.8,
        rot=0
    )

    ax.set_title(title)
    ax.set_xlabel("RAG Configuration")
    ax.set_ylabel("Score (0-1)")
    ax.set_ylim(0, 1.1)
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()

    plt.savefig(
        FIGURES_DIR / filename,
        dpi=200,
        bbox_inches="tight"
    )

    plt.close()


def plot_latency(df):

    columns = [
        "mean_latency_seconds",
        "median_latency_seconds",
        "p95_latency_seconds"
    ]

    data = df[columns].rename(columns={
        "mean_latency_seconds": "Mean",
        "median_latency_seconds": "Median",
        "p95_latency_seconds": "P95"
    })

    ax = data.plot(
        kind="bar",
        figsize=(10, 6),
        rot=0
    )

    ax.set_title("Response Latency Comparison")
    ax.set_xlabel("RAG Configuration")
    ax.set_ylabel("Latency (seconds)")
    ax.grid(axis="y", alpha=0.3)

    plt.tight_layout()

    plt.savefig(
        FIGURES_DIR / "04_latency_comparison.png",
        dpi=200,
        bbox_inches="tight"
    )

    plt.close()


def plot_quality_latency(df):

    fig, ax = plt.subplots(figsize=(8, 6))

    colors = {
        "A": "#2563eb",
        "B": "#0d9488",
        "C": "#ea580c"
    }

    for config, row in df.iterrows():

        latency = row["answerable_mean_latency_seconds"]

        correctness = row["answer_correctness"]

        if pd.isna(latency) or pd.isna(correctness):
            continue

        ax.scatter(
            latency,
            correctness,
            s=150,
            color=colors[config]
        )

        ax.annotate(
            f"Config {config}",
            (latency, correctness),
            xytext=(7, 7),
            textcoords="offset points"
        )

    ax.set_title("Answer Quality vs Latency")
    ax.set_xlabel("Mean Answerable Latency (seconds)")
    ax.set_ylabel("Answer Correctness Score")
    ax.set_ylim(0, 1.1)
    ax.grid(alpha=0.3)

    plt.tight_layout()

    plt.savefig(
        FIGURES_DIR / "05_quality_latency_tradeoff.png",
        dpi=200,
        bbox_inches="tight"
    )

    plt.close()


def print_best(df, metric, minimize=False):

    values = df[metric].dropna()

    if values.empty:
        print(f"{metric}: Not available")
        return

    best_value = (
        values.min() if minimize else values.max()
    )

    best_configs = values[
        values == best_value
    ].index.tolist()

    print(
        f"{metric}: "
        f"Config {', '.join(best_configs)} "
        f"({best_value:.4f})"
    )


def compare_configurations():

    print("=" * 60)
    print("KNOWFLOW AI - FINAL CONFIGURATION COMPARISON")
    print("=" * 60)

    FIGURES_DIR.mkdir(parents=True, exist_ok=True)

    retrieval = read_summary(
        "retrieval_summary.csv",
        [
            "precision",
            "recall",
            "hit_rate",
            "mrr",
            "ndcg",
            "complete_evidence"
        ],
        k=TOP_K
    )

    citations = read_summary(
        "citation_summary.csv",
        [
            "citation_presence",
            "citation_validity",
            "citation_relevance",
            "citation_coverage"
        ]
    )

    judge = read_summary(
        "judge_summary.csv",
        [
            "answer_correctness",
            "faithfulness",
            "temporal_accuracy",
            "behavior_accuracy",
            "abstention_accuracy",
            "faithfulness_scored"
        ]
    )

    performance = read_summary(
        "performance_summary.csv",
        [
            "mean_latency_seconds",
            "median_latency_seconds",
            "p95_latency_seconds",
            "sequential_qps"
        ]
    )

    answerable = read_summary(
        "performance_answerable.csv",
        ["mean_latency_seconds"]
    ).rename(columns={
        "mean_latency_seconds": "answerable_mean_latency_seconds"
    })

    final_df = pd.concat(
        [retrieval, citations, judge, performance, answerable],
        axis=1
    )

    final_df.to_csv(
        EVALUATION_DIR / "final_configuration_comparison.csv"
    )

    # Visualization 1: Retrieval quality
    plot_scores(
        final_df,
        {
            "precision": "Precision",
            "recall": "Recall",
            "mrr": "MRR",
            "ndcg": "nDCG",
            "complete_evidence": "Complete Evidence"
        },
        "Retrieval Performance at K=5",
        "01_retrieval_comparison.png"
    )

    # Visualization 2: Answer quality
    plot_scores(
        final_df,
        {
            "answer_correctness": "Correctness",
            "faithfulness": "Faithfulness",
            "temporal_accuracy": "Temporal Accuracy",
            "abstention_accuracy": "Abstention"
        },
        "Answer Generation Performance",
        "02_answer_comparison.png"
    )

    # Visualization 3: Citation quality
    plot_scores(
        final_df,
        {
            "citation_presence": "Presence",
            "citation_validity": "Validity",
            "citation_relevance": "Relevance",
            "citation_coverage": "Evidence Coverage"
        },
        "Citation Performance",
        "03_citation_comparison.png"
    )

    # Visualization 4: Latency
    plot_latency(final_df)

    # Visualization 5: Quality vs latency
    plot_quality_latency(final_df)

    print("\nFINAL COMPARISON")
    print("-" * 60)

    print(final_df.T.round(4).to_string())

    print("\nBEST CONFIGURATION BY METRIC")
    print("-" * 60)

    metrics = [
        "recall",
        "mrr",
        "ndcg",
        "complete_evidence",
        "answer_correctness",
        "temporal_accuracy",
        "citation_relevance",
        "abstention_accuracy"
    ]

    for metric in metrics:
        print_best(final_df, metric)

    print_best(
        final_df,
        "mean_latency_seconds",
        minimize=True
    )

    print("\nFinal report saved successfully.")
    print("Visualizations saved to:", FIGURES_DIR)


if __name__ == "__main__":
    compare_configurations()