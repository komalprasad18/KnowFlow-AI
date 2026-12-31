import argparse
import csv
import math
import re
import time

from collections import Counter
from datetime import datetime
from pathlib import Path
from statistics import mean, median


# =========================================================
# CONFIGURATION
# =========================================================

ROOT = Path(__file__).resolve().parents[1]

EVALUATION_DIR = (
    ROOT
    / "data"
    / "evaluation"
)

BENCHMARK = (
    EVALUATION_DIR
    / "unseen_benchmark.csv"
)

EXTRA_FIELDS = [

    "status",

    "resolution",

    "method",

    "retrieved_ids",

    "cited_ids",

    "invalid_refs",

    "evidence_complete",

    "required_cited",

    "generated_answer",

    "retrieval_ms",

    "generation_ms",

    "wall_seconds",

    "error",

    "grade",

    "notes"
]


# =========================================================
# READ CSV
# =========================================================

def read_csv(path):

    if not path.exists():

        raise FileNotFoundError(
            f"Missing file: {path}"
        )

    with path.open(

        encoding="utf-8-sig",

        newline=""

    ) as file:

        return list(
            csv.DictReader(file)
        )


# =========================================================
# PARSE EVIDENCE GROUPS
# =========================================================

def evidence_groups(row):

    return [

        {

            value.strip()

            for value in group.split("|")

            if value.strip()
        }

        for group in row["evidence_groups"].split(";")

        if group.strip()
    ]


# =========================================================
# BENCHMARK VALIDATION
# =========================================================

def validate_benchmark(rows):

    expected_ids = Counter(

        f"U{index:02}"

        for index in range(1, 31)
    )

    actual_ids = Counter(

        row["question_id"]

        for row in rows
    )

    if actual_ids != expected_ids:

        raise ValueError(

            "Expected U01 through U30 exactly once."
        )

    for row in rows:

        groups = evidence_groups(row)

        expected_behavior = (

            "answer"

            if groups

            else "abstain"
        )

        if (

            row["user_role"] != "employee"

            or not row["question"].strip()

            or not row["reference_answer"].strip()

            or row["expected_behavior"] != expected_behavior
        ):

            raise ValueError(

                "Invalid benchmark row: "

                + row["question_id"]
            )


# =========================================================
# RESPONSE AND EVIDENCE EVALUATION
# =========================================================

def evaluate_response(

    row,

    result,

    allowed_ids,

    insufficient_evidence
):

    sources = result.get("sources") or []

    retrieved_ids = [

        source["chunk_id"]

        for source in sources
    ]


    # =====================================================
    # 1. AUTHORIZATION VERIFICATION
    # =====================================================

    if not set(retrieved_ids).issubset(allowed_ids):

        return {

            "status": "ACCESS_FAILURE",

            "error": "Unauthorized source suppressed."
        }


    # =====================================================
    # 2. RESPONSE METADATA
    # =====================================================

    answer = result["answer"].strip()

    method = result.get(
        "answer_method",
        ""
    )

    resolution = result.get(
        "resolution_status",
        ""
    )


    # =====================================================
    # 3. EXTRACT CITATIONS
    # =====================================================

    citation_ids = set(

        re.findall(

            r"\[(S\d+)\]",

            answer
        )
    )

    source_map = {

        f"S{index}": chunk_id

        for index, chunk_id in enumerate(

            retrieved_ids,

            start=1
        )
    }

    invalid_refs = (

        citation_ids

        - source_map.keys()
    )

    cited_ids = {

        source_map[citation]

        for citation in citation_ids

        if citation in source_map
    }


    # =====================================================
    # 4. RESPONSE CLASSIFICATION
    # =====================================================

    if resolution in (

        "access_denied",

        "coverage_gap",

        "clarification",

        "unresolved_overlap"
    ):

        status = resolution.upper()

    elif not answer:

        status = "EMPTY"

    elif (

        method == "policy_excerpt"

        or answer.startswith(
            "Policy excerpts only."
        )
    ):

        status = "EXCERPT"

    elif answer == insufficient_evidence:

        status = "ABSTAINED"

    elif answer.startswith("Partial answer"):

        status = "PARTIAL"

    elif method == "direct":

        status = "DIRECT"

    else:

        status = "ANSWERED"


    # =====================================================
    # 5. EVIDENCE COMPLETENESS
    # =====================================================

    required = evidence_groups(row)

    if required:

        evidence_complete = int(

            all(

                group.intersection(retrieved_ids)

                for group in required
            )
        )

        required_cited = int(

            all(

                group.intersection(cited_ids)

                for group in required
            )
        )

    else:

        evidence_complete = ""

        required_cited = ""


    # =====================================================
    # 6. RETURN EVALUATION RECORD
    # =====================================================

    return {

        "status": status,

        "method": method,

        "resolution": resolution,

        "retrieved_ids": ";".join(
            retrieved_ids
        ),

        "cited_ids": ";".join(
            sorted(cited_ids)
        ),

        "invalid_refs": ";".join(
            sorted(invalid_refs)
        ),

        "evidence_complete": evidence_complete,

        "required_cited": required_cited,

        "generated_answer": answer,

        "retrieval_ms": result.get(
            "retrieval_time",
            ""
        ),

        "generation_ms": result.get(
            "generation_time",
            ""
        )
    }


# =========================================================
# DISPLAY METRIC
# =========================================================

def display_metric(label, passed, total):

    if total:

        percentage = passed / total * 100

        print(

            f"{label}: "

            f"{passed}/{total} "

            f"({percentage:.2f}%)"
        )

    else:

        print(f"{label}: N/A")


# =========================================================
# LATENCY SUMMARY
# =========================================================

def latency_summary(label, times):

    if not times:

        return

    ordered = sorted(times)

    p95 = ordered[

        math.ceil(
            0.95 * len(ordered)
        ) - 1
    ]

    print("\n" + label)

    print("-" * 65)

    print(
        f"Average latency: {mean(times):.3f} seconds"
    )

    print(
        f"Median latency: {median(times):.3f} seconds"
    )

    print(
        f"P95 latency: {p95:.3f} seconds"
    )

    print(
        f"Minimum latency: {min(times):.3f} seconds"
    )

    print(
        f"Maximum latency: {max(times):.3f} seconds"
    )


# =========================================================
# EVALUATION SUMMARY
# =========================================================

def print_summary(rows):

    print("\n" + "=" * 70)

    print("KNOWFLOW AI - UNSEEN EVALUATION SUMMARY")

    print("=" * 70)

    print(
        "Total questions:",
        len(rows)
    )

    statuses = Counter(

        row["status"]

        for row in rows
    )

    print("\nResponse distribution")

    print("-" * 65)

    for status, count in statuses.items():

        print(
            f"{status}: {count}"
        )


    # =====================================================
    # CATEGORY-WISE RESULTS
    # =====================================================

    categories = sorted({

        row["category"]

        for row in rows
    })

    print("\nCategory-wise results")

    print("-" * 65)

    for category in categories:

        category_rows = [

            row

            for row in rows

            if row["category"] == category
        ]

        distribution = Counter(

            row["status"]

            for row in category_rows
        )

        print(

            f"{category}: "

            f"{dict(distribution)}"
        )


    # =====================================================
    # ANSWERABLE AND UNANSWERABLE QUESTIONS
    # =====================================================

    answerable = [

        row

        for row in rows

        if row["expected_behavior"] == "answer"
    ]

    unanswerable = [

        row

        for row in rows

        if row["expected_behavior"] == "abstain"
    ]

    print("\nRetrieval and citation metrics")

    print("-" * 65)

    evidence_passed = sum(

        str(row.get("evidence_complete")) == "1"

        for row in answerable
    )

    citation_passed = sum(

        str(row.get("required_cited")) == "1"

        for row in answerable
    )

    display_metric(

        "Evidence completeness",

        evidence_passed,

        len(answerable)
    )

    display_metric(

        "Required citation coverage",

        citation_passed,

        len(answerable)
    )

    invalid_citation_count = sum(

        bool(row.get("invalid_refs"))

        for row in rows
    )

    print(

        "Responses with invalid citations:",

        invalid_citation_count
    )


    # =====================================================
    # BEHAVIOUR METRICS
    # =====================================================

    correct_abstentions = sum(

        row["status"] == "ABSTAINED"

        for row in unanswerable
    )

    incorrect_abstentions = sum(

        row["status"] == "ABSTAINED"

        for row in answerable
    )

    answered = sum(

        row["status"] == "ANSWERED"

        for row in answerable
    )

    print("\nBehaviour metrics")

    print("-" * 65)

    display_metric(

        "Strict abstention accuracy",

        correct_abstentions,

        len(unanswerable)
    )

    display_metric(

        "Answered response rate",

        answered,

        len(answerable)
    )

    print(

        "Incorrect abstentions:",

        incorrect_abstentions
    )

    print(

        "Partial responses:",

        statuses["PARTIAL"]
    )

    print(

        "Evidence fallbacks:",

        statuses["EXCERPT"]
    )

    print(

        "Request errors:",

        statuses["ERROR"]
    )

    print(

        "Authorization failures:",

        statuses["ACCESS_FAILURE"]
    )


    # =====================================================
    # PERFORMANCE METRICS
    # =====================================================

    times = [

        float(row["wall_seconds"])

        for row in rows
    ]

    latency_summary(

        "All requests",

        times
    )

    latency_summary(

        "Excluding first request",

        times[1:]
    )


    # =====================================================
    # QUESTIONS REQUIRING REVIEW
    # =====================================================

    print("\nQuestions requiring attention")

    print("-" * 65)

    flagged = []

    for row in rows:

        reasons = []

        if row["expected_behavior"] == "answer":

            if row["status"] != "ANSWERED":

                reasons.append(
                    row["status"]
                )

            if str(
                row.get("evidence_complete")
            ) != "1":

                reasons.append(
                    "Incomplete retrieval"
                )

            if str(
                row.get("required_cited")
            ) != "1":

                reasons.append(
                    "Missing required citation"
                )

        elif row["status"] != "ABSTAINED":

            reasons.append(
                "Review abstention behaviour"
            )

        if row.get("invalid_refs"):

            reasons.append(
                "Invalid citation"
            )

        if reasons:

            flagged.append(
                row["question_id"]
            )

            print(

                row["question_id"],

                "-",

                ", ".join(reasons)
            )

    if not flagged:

        print(
            "No automatic checks failed."
        )

    print(
        "\nFlagged questions:",
        len(flagged)
    )


    # =====================================================
    # MANUAL FACTUAL CORRECTNESS
    # =====================================================

    grades = [

        (row.get("grade") or "").strip().upper()

        for row in rows
    ]

    print("\nFactual correctness review")

    print("-" * 65)

    if all(

        grade in {

            "PASS",

            "PARTIAL",

            "FAIL"

        }

        for grade in grades
    ):

        display_metric(

            "Strict reviewed pass rate",

            grades.count("PASS"),

            len(rows)
        )

        print(

            "Partial:",

            grades.count("PARTIAL")
        )

        print(

            "Failed:",

            grades.count("FAIL")
        )

    else:

        print(
            "Factual correctness review pending."
        )

    print("\n" + "=" * 70)


# =========================================================
# MAIN EVALUATION
# =========================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(

        "--pause",

        type=float,

        default=10
    )

    parser.add_argument(

        "--review",

        type=Path
    )

    args = parser.parse_args()

    rows = read_csv(

        args.review or BENCHMARK
    )

    validate_benchmark(rows)


    # Review saved results without calling Gemini.

    if args.review:

        print_summary(rows)

        return


    # =====================================================
    # IMPORT PIPELINE
    # =====================================================

    from intelligence.rag_pipeline import (
        RAGPipeline
    )

    from intelligence.evidence_validator import (
        INSUFFICIENT_EVIDENCE
    )

    from security.access_control import (
        AccessController
    )


    # =====================================================
    # CHECK EVIDENCE PERMISSIONS
    # =====================================================

    access = AccessController()

    allowed_ids = access.get_allowed_chunk_ids(

        "employee"
    )

    for row in rows:

        for group in evidence_groups(row):

            if not group.intersection(allowed_ids):

                raise ValueError(

                    "Check evidence permissions for "

                    + row["question_id"]
                )


    # =====================================================
    # CREATE TIMESTAMPED OUTPUT
    # =====================================================

    timestamp = datetime.now().strftime(

        "%Y%m%d_%H%M%S_%f"
    )

    output_file = (

        EVALUATION_DIR

        / f"unseen_audit_{timestamp}.csv"
    )

    print("=" * 70)

    print("KNOWFLOW AI - UNSEEN QUESTION EVALUATION")

    print("=" * 70)

    print("Total questions:", len(rows))

    print("Configuration: C")

    print("Role: employee")

    print("Top K: 5")

    print("Pause:", args.pause, "seconds")

    print("Output:", output_file)

    pipeline = RAGPipeline()

    results = []


    # =====================================================
    # EXECUTE QUESTION-BY-QUESTION EVALUATION
    # =====================================================

    try:

        with output_file.open(

            "x",

            encoding="utf-8-sig",

            newline=""

        ) as file:

            writer = csv.DictWriter(

                file,

                fieldnames=(

                    list(rows[0])

                    + EXTRA_FIELDS
                )
            )

            writer.writeheader()

            for index, row in enumerate(

                rows,

                start=1
            ):

                print("\n" + "-" * 70)

                print(

                    "Question ID:",

                    row["question_id"]
                )

                print(

                    "Category:",

                    row["category"]
                )

                print(

                    "Question:",

                    row["question"]
                )

                print("-" * 70)

                start = time.perf_counter()

                try:

                    result = pipeline.ask(

                        question=row["question"],

                        configuration="C",

                        user_role="employee",

                        top_k=5
                    )

                    elapsed = (

                        time.perf_counter() - start
                    )

                    evaluation = evaluate_response(

                        row,

                        result,

                        access.get_allowed_chunk_ids(
                            "employee"
                        ),

                        INSUFFICIENT_EVIDENCE
                    )

                except Exception as exc:

                    elapsed = (

                        time.perf_counter() - start
                    )

                    code = getattr(

                        exc,

                        "status_code",

                        getattr(
                            exc,
                            "status",
                            ""
                        )
                    )

                    evaluation = {

                        "status": "ERROR",

                        "error": (

                            f"{type(exc).__name__} "

                            f"{code}"
                        )
                    }


                # =========================================
                # SAVE RESULT IMMEDIATELY
                # =========================================

                record = {

                    **row,

                    **evaluation,

                    "wall_seconds": round(
                        elapsed,
                        4
                    )
                }

                writer.writerow(record)

                file.flush()

                results.append(record)


                # =========================================
                # PRINT DIAGNOSTICS
                # =========================================

                print(

                    "Status:",

                    record["status"]
                )

                print(

                    "Expected:",

                    row["reference_answer"]
                )

                print(

                    "Generated:",

                    record.get(
                        "generated_answer",
                        ""
                    )
                )

                print(

                    "Answer method:",

                    record.get("method", "")
                )

                print(

                    "Resolution:",

                    record.get("resolution", "")
                )

                print(

                    "Retrieved IDs:",

                    record.get("retrieved_ids", "")
                )

                print(

                    "Cited IDs:",

                    record.get("cited_ids", "")
                )

                print(

                    "Evidence complete:",

                    record.get("evidence_complete", "")
                )

                print(

                    "Required evidence cited:",

                    record.get("required_cited", "")
                )

                print(

                    "Invalid citations:",

                    record.get("invalid_refs", "")
                )

                print(

                    "Total time:",

                    round(elapsed, 3),

                    "seconds"
                )

                if record.get("error"):

                    print(

                        "Error:",

                        record["error"]
                    )

                print(

                    f"Progress: {index} / {len(rows)}"
                )


                # Stop immediately upon unauthorized output.

                if record["status"] == "ACCESS_FAILURE":

                    raise RuntimeError(

                        "Unauthorized evidence detected. "
                        "Audit stopped."
                    )


                # Pause between API requests.

                if (

                    index < len(rows)

                    and args.pause > 0
                ):

                    time.sleep(args.pause)

    finally:

        pipeline.close()


    # =====================================================
    # FINAL SUMMARY
    # =====================================================

    print_summary(results)

    print(

        "Results saved to:",

        output_file
    )


if __name__ == "__main__":

    main()