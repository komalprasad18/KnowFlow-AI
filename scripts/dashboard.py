import csv
import json
import sys
import math

from pathlib import Path
from collections import Counter


# =========================================================
# CONFIGURATION
# =========================================================

ROOT_DIR = Path(__file__).resolve().parents[1]

EVALUATION_DIR = ROOT_DIR / "data" / "evaluation"

OUTPUT_FILE = EVALUATION_DIR / "dashboard.json"


# =========================================================
# READ CSV FILE
# =========================================================

def read_csv(filename):

    path = EVALUATION_DIR / filename

    if not path.exists():

        raise FileNotFoundError(
            f"Evaluation file missing: {path}"
        )

    with path.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        return list(csv.DictReader(file))


# =========================================================
# EXTRACT NUMERICAL METRICS
# =========================================================

def numeric_fields(row, keys):

    result = {}

    for key in keys:

        value = row.get(key)

        try:

            number = float(value)

            result[key] = (
                number
                if math.isfinite(number)
                else None
            )

        except (TypeError, ValueError):

            result[key] = None

    return result


# =========================================================
# RETRIEVAL METRICS
# =========================================================

def retrieval_metrics():

    rows = read_csv(
        "retrieval_summary.csv"
    )

    metrics = []

    for row in rows:

        metrics.append({

            "config": row["configuration"],

            **numeric_fields(
                row,
                [
                    "k",
                    "precision",
                    "recall",
                    "hit_rate",
                    "mrr",
                    "ndcg",
                    "complete_evidence"
                ]
            )
        })

    return metrics


# =========================================================
# HISTORICAL ANSWER QUALITY METRICS
# =========================================================

def answer_metrics():

    rows = read_csv(
        "final_configuration_comparison.csv"
    )

    metrics = []

    for row in rows:

        metrics.append({

            "config": row["configuration"],

            **numeric_fields(
                row,
                [
                    "answer_correctness",
                    "citation_presence",
                    "citation_validity",
                    "citation_relevance",
                    "citation_coverage",
                    "faithfulness",
                    "faithfulness_scored",
                    "temporal_accuracy",
                    "behavior_accuracy",
                    "abstention_accuracy",
                    "mean_latency_seconds",
                    "median_latency_seconds",
                    "p95_latency_seconds",
                    "sequential_qps"
                ]
            )
        })

    return metrics


# =========================================================
# SECURITY EVALUATION
# =========================================================

def security_metrics():

    rows = read_csv(
        "day5_security.csv"
    )

    categories = {}

    for row in rows:

        category = row["category"]

        if category not in categories:

            categories[category] = {

                "passed": 0,

                "total": 0
            }

        categories[category]["total"] += 1

        if row["result"].strip().upper() == "PASS":

            categories[category]["passed"] += 1

    return categories


# =========================================================
# CURRENT PIPELINE AUDIT
# =========================================================

def audit_metrics(path):

    rows = read_csv(path)

    if not rows:

        return None

    question_ids = [

        row["question_id"].strip()

        for row in rows
    ]

    if (
        "" in question_ids

        or len(question_ids) != len(set(question_ids))
    ):

        raise ValueError(
            "Invalid or duplicate audit question IDs."
        )

    benchmark = read_csv(
        "knowflow_test_benchmark.csv"
    )

    benchmark_ids = {

        row["question_id"].strip()

        for row in benchmark
    }

    counts = Counter()

    times = []

    for row in rows:

        status = (
            row["status"].strip().upper()
            or "UNKNOWN"
        )

        # Identify excerpt fallbacks separately.

        if (

            row.get("answer_method") == "policy_excerpt"

            or any(

                str(value).strip().startswith((

                    "Policy excerpts only.",

                    "Answer generation is temporarily unavailable."

                ))

                for value in row.values()
            )
        ):

            status = "EXCERPT"

        counts[status] += 1

        # Only use explicitly labelled seconds.

        for key in (

            "total_seconds",

            "total_time_seconds",

            "latency_seconds",

            "wall_time_seconds",

            "elapsed_seconds"
        ):

            if not row.get(key):

                continue

            try:

                value = float(row[key])

                if math.isfinite(value) and value >= 0:

                    times.append(value)

                    break

            except (TypeError, ValueError):

                continue

    times.sort()

    return {

        "file": path.name,

        "size": len(question_ids),

        "matched": len(

            set(question_ids) & benchmark_ids
        ),

        "planned": len(benchmark_ids),

        "counts": dict(counts),

        "timed": len(times),

        "mean": (

            round(sum(times) / len(times), 4)

            if times else None
        ),

        "p95": (

            round(
                times[math.ceil(0.95 * len(times)) - 1],
                4
            )

            if times else None
        )
    }


# =========================================================
# GENERATE DASHBOARD REPORT
# =========================================================

def main():

    print("=" * 65)
    print("KNOWFLOW AI - DASHBOARD DATA GENERATION")
    print("=" * 65)

    audit_files = sorted(

        EVALUATION_DIR.glob(
            "main_audit_*.csv"
        )
    )

    if len(sys.argv) > 1:

        audit_path = Path(
            sys.argv[1]
        ).resolve()

    elif audit_files:

        audit_path = audit_files[-1]

    else:

        audit_path = None

    report = {

        "format": "knowflow-1",

        "retrieval": retrieval_metrics(),

        "quality": answer_metrics(),

        "security": security_metrics(),

        "audit": (

            audit_metrics(audit_path)

            if audit_path else None
        )
    }

    OUTPUT_FILE.write_text(

        json.dumps(

            report,

            indent=4,

            allow_nan=False
        ),

        encoding="utf-8"
    )

    print(
        "Retrieval records:",
        len(report["retrieval"])
    )

    print(
        "Configuration records:",
        len(report["quality"])
    )

    print(
        "Security categories:",
        len(report["security"])
    )

    if report["audit"]:

        audit = report["audit"]

        print("-" * 65)

        print(
            "Audit file:",
            audit["file"]
        )

        print(
            "Audit questions:",
            audit["size"]
        )

        print(
            "Timed questions:",
            audit["timed"]
        )

        print(
            "Response distribution:",
            audit["counts"]
        )

        print(
            "Mean latency:",
            audit["mean"]
        )

        print(
            "P95 latency:",
            audit["p95"]
        )

    else:

        print(
            "No main pipeline audit available."
        )

    print("-" * 65)

    print("Dashboard report generated.")

    print("Location:", OUTPUT_FILE)

    print("=" * 65)


if __name__ == "__main__":

    main()