import json
import re
from pathlib import Path

import pandas as pd

from evaluation.retrieval_metrics import parse_evidence_groups


ROOT_DIR = Path(__file__).resolve().parents[1]

EVALUATION_DIR = ROOT_DIR / "data" / "evaluation"

ANSWERS_PATH = EVALUATION_DIR / "answer_results.csv"

BENCHMARK_PATH = EVALUATION_DIR / "knowflow_test_benchmark.csv"

CONFIGURATIONS = ["A", "B", "C"]


def extract_citations(answer):

    return set(re.findall(r"\[(S\d+)\]", str(answer)))


def get_evidence_id(source):

    metadata = source.get("metadata") or {}

    def get_field(name):
        return source.get(name) or metadata.get(name)

    evidence_id = get_field("evidence_id")

    if evidence_id:
        return str(evidence_id)

    record_id = get_field("record_id")
    section_number = get_field("section_number")

    if not record_id:

        policy_id = get_field("policy_id")
        version = get_field("version")

        if policy_id and version:
            version = str(version).removeprefix("v")
            record_id = f"{policy_id}-v{version}"

    if not record_id or section_number is None:
        raise ValueError(
            f"Missing source metadata: {list(source.keys())}"
        )

    section_number = str(section_number).removeprefix("s")

    return f"{record_id}-s{section_number}"


def build_source_map(sources):

    source_map = {}

    for index, source in enumerate(sources, start=1):

        label = f"S{index}"

        # Use explicit citation label if available
        for field in [
            "citation_id",
            "source_label",
            "citation",
            "source_id"
        ]:

            value = str(source.get(field, ""))

            match = re.fullmatch(r"\[?(S\d+)\]?", value)

            if match:
                label = match.group(1)
                break

        source_map[label] = get_evidence_id(source)

    return source_map


def calculate_citation_metrics(
    answer,
    sources,
    evidence_groups,
    expected_behavior
):

    citations = extract_citations(answer)

    source_map = build_source_map(sources)

    valid_citations = citations.intersection(source_map)

    cited_evidence = {
        source_map[label]
        for label in valid_citations
    }

    metrics = {
        "citation_count": len(citations),
        "invalid_citation_count": len(citations - valid_citations),
        "cited_evidence": ";".join(sorted(cited_evidence))
    }

    # Unanswerable questions have no reference evidence
    if expected_behavior == "abstain":

        metrics.update({
            "citation_presence": None,
            "citation_validity": None,
            "citation_relevance": None,
            "citation_coverage": None
        })

        return metrics

    relevant_ids = set().union(*evidence_groups)

    relevant_citations = [
        label for label in valid_citations
        if source_map[label] in relevant_ids
    ]

    matched_groups = sum(
        bool(group.intersection(cited_evidence))
        for group in evidence_groups
    )

    metrics.update({
        "citation_presence": int(bool(citations)),

        "citation_validity": (
            len(valid_citations) / len(citations)
            if citations else 0.0
        ),

        "citation_relevance": (
            len(relevant_citations) / len(citations)
            if citations else 0.0
        ),

        "citation_coverage": (
            matched_groups / len(evidence_groups)
            if evidence_groups else 0.0
        )
    })

    return metrics


def evaluate_citations():

    print("=" * 60)
    print("KNOWFLOW AI - CITATION EVALUATION")
    print("=" * 60)

    answers = pd.read_csv(ANSWERS_PATH).fillna("")

    benchmark = pd.read_csv(BENCHMARK_PATH)

    expected_pairs = {
        (question_id, config)
        for question_id in benchmark["question_id"]
        for config in CONFIGURATIONS
    }

    actual_pairs = set(zip(
        answers["question_id"],
        answers["configuration"]
    ))

    if (
        actual_pairs != expected_pairs
        or len(answers) != len(expected_pairs)
    ):
        raise ValueError(
            "Answer generation evaluation is incomplete "
            "or contains duplicate records."
        )

    results = []

    for _, row in answers.iterrows():

        sources = json.loads(row["sources"] or "[]")

        evidence_groups = parse_evidence_groups(
            row["evidence_groups"]
        )

        metrics = calculate_citation_metrics(
            answer=row["generated_answer"],
            sources=sources,
            evidence_groups=evidence_groups,
            expected_behavior=row["expected_behavior"]
        )

        source_text_count = sum(
            bool(
                source.get("text")
                or source.get("content")
                or (source.get("metadata") or {}).get("text")
            )
            for source in sources
        )

        results.append({
            "question_id": row["question_id"],
            "configuration": row["configuration"],
            "category": row["category"],
            "expected_behavior": row["expected_behavior"],
            "source_count": len(sources),
            "sources_with_text": source_text_count,
            **metrics
        })

    results_df = pd.DataFrame(results)

    metric_columns = [
        "citation_presence",
        "citation_validity",
        "citation_relevance",
        "citation_coverage"
    ]

    summary = (
        results_df
        .groupby("configuration")[metric_columns]
        .mean()
        .reset_index()
    )

    results_df.to_csv(
        EVALUATION_DIR / "citation_results.csv",
        index=False
    )

    summary.to_csv(
        EVALUATION_DIR / "citation_summary.csv",
        index=False
    )

    print("\nTotal evaluated answers:", len(results_df))

    print("\nCITATION EVALUATION SUMMARY")
    print("-" * 60)

    print(summary.round(4).to_string(index=False))

    print("\nTotal invalid citations:",
          results_df["invalid_citation_count"].sum())

    print("Sources with text:",
          results_df["sources_with_text"].sum())

    print("Total sources:",
          results_df["source_count"].sum())

    print("\nResults saved successfully.")


if __name__ == "__main__":
    evaluate_citations()