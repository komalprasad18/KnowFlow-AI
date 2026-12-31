import argparse
import csv
import re
import statistics
import sys
import time

from collections import Counter
from datetime import datetime
from pathlib import Path

from intelligence.answer_generator import (
    AnswerGenerationError
)

from intelligence.evidence_validator import (
    INSUFFICIENT_EVIDENCE,
    EvidenceValidator,
    check_numbers
)

from intelligence.rag_pipeline import RAGPipeline

from intelligence.resilience import (
    TemporaryFailure,
    attempts,
    excerpts
)


# =========================================================
# CONFIGURATION
# =========================================================

BASE = (

    Path(__file__).resolve().parents[1]

    / "data"

    / "evaluation"
)


# =========================================================
# PIPELINE WITH RETRIEVAL OBSERVATION
# =========================================================

class AuditPipeline(RAGPipeline):

    def retrieve_details(self, *args, **kwargs):

        result = super().retrieve_details(
            *args,
            **kwargs
        )

        # Preserve retrieval results before generation.

        self.ids = [

            chunk["chunk_id"]

            for chunk in result["chunks"]
        ]

        self.resolution = result["status"]

        self.split = time.perf_counter()

        return result


# =========================================================
# EVALUATE ONE QUESTION
# =========================================================

def evaluate(
    pipeline,
    row,
    diagnose=False
):

    role = row["user_role"]

    question = row["question"]

    pipeline.ids = None

    pipeline.resolution = ""

    pipeline.split = None

    attempts.set(())

    answer = ""

    error = ""

    fallback = ""

    method = ""

    trace = {

        "claim": 0,

        "reason": "",

        "source": ""
    }

    # Optional local diagnostics.
    # Records validation reason and claim position.
    # Does not save rejected model text or credentials.

    def observe(frame, event, value):

        if frame.f_code is check_numbers.__code__:

            if event == "call":

                trace["claim"] += 1

            elif event == "return" and value:

                local = frame.f_locals

                source = (

                    local.get("source")

                    or local.get("src")

                    or {}
                )

                trace["source"] = source.get(
                    "source_id",
                    ""
                )

        elif (

            frame.f_code is EvidenceValidator.reject.__code__

            and event == "call"
        ):

            trace["reason"] = frame.f_locals.get(
                "reason",
                ""
            )

    previous_profile = sys.getprofile()

    start = time.perf_counter()

    try:

        if diagnose:

            sys.setprofile(observe)

        response = pipeline.ask(

            question=question,

            user_role=role,

            top_k=5
        )

        answer = response["answer"].strip()

        method = response["answer_method"]

        if not answer:

            status = "EMPTY"

        elif answer == INSUFFICIENT_EVIDENCE:

            status = "ABSTAINED"

        elif answer.startswith("Partial answer"):

            status = "PARTIAL"

        elif method == "generated":

            status = "ANSWERED"

        else:

            status = "DIRECT"


    # =====================================================
    # PROVIDER FAILURES
    # =====================================================

    except TemporaryFailure as exc:

        if exc.status == 429:

            status = "RATE_LIMITED"

        else:

            status = "PROVIDER_ERROR"

        error = str(exc.status)

        # Check whether the API could provide excerpts.
        # Do not mark fallback as a generated answer.

        fallback = bool(

            excerpts(

                question,

                exc.chunks,

                role
            )
        )


    # =====================================================
    # GENERATION AND VALIDATION FAILURES
    # =====================================================

    except AnswerGenerationError as exc:

        error = (

            trace["reason"]

            or str(exc.status_code)
        )

        if trace["reason"]:

            status = "VALIDATION_ERROR"

        else:

            status = "GENERATION_ERROR"

        if exc.status_code == 403:

            status = "SECURITY_ERROR"


    except PermissionError:

        status = "SECURITY_ERROR"


    except Exception as exc:

        status = "PIPELINE_ERROR"

        error = type(exc).__name__


    finally:

        if diagnose:

            sys.setprofile(previous_profile)

    end = time.perf_counter()


    # =====================================================
    # RETRIEVAL EVIDENCE CHECK
    # =====================================================

    retrieved_ids = pipeline.ids or []

    groups = [

        set(group.strip().split("|"))

        for group in row["evidence_groups"].split(";")

        if group.strip()
    ]

    evidence_complete = ""

    if groups and pipeline.ids is not None:

        evidence_complete = all(

            group.intersection(retrieved_ids)

            for group in groups
        )


    # =====================================================
    # CITATION CHECK
    # =====================================================

    labels = [

        int(value)

        for value in re.findall(
            r"\[S(\d+)\]",
            answer
        )
    ]

    cited_ids = {

        retrieved_ids[index - 1]

        for index in labels

        if 1 <= index <= len(retrieved_ids)
    }

    citation_ids_valid = ""

    if labels:

        citation_ids_valid = all(

            1 <= index <= len(retrieved_ids)

            for index in labels
        )

    cited_required_evidence = ""

    if groups and answer:

        cited_required_evidence = all(

            group.intersection(cited_ids)

            for group in groups
        )


    # =====================================================
    # PERFORMANCE METRICS
    # =====================================================

    retrieval_seconds = ""

    generation_seconds = ""

    if pipeline.split is not None:

        retrieval_seconds = round(

            pipeline.split - start,

            4
        )

        generation_seconds = round(

            end - pipeline.split,

            4
        )


    # =====================================================
    # RESULT
    # =====================================================

    return {

        **row,

        "status": status,

        "generated_answer": answer,

        "answer_method": method,

        "resolution_status": pipeline.resolution,

        "retrieved_ids": ";".join(retrieved_ids),

        "evidence_complete": evidence_complete,

        "citation_ids_valid": citation_ids_valid,

        "cited_required_evidence":
            cited_required_evidence,

        "provider_attempts": ",".join(
            attempts.get()
        ),

        "fallback_available": fallback,

        "error": error,

        "failed_claim": (
            trace["claim"]
            if trace["source"]
            else ""
        ),

        "failed_source": trace["source"],

        "retrieval_seconds": retrieval_seconds,

        "generation_seconds": generation_seconds,

        "total_seconds": round(
            end - start,
            4
        )
    }


# =========================================================
# MAIN AUDIT
# =========================================================

def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--ids",
        nargs="+"
    )

    parser.add_argument(
        "--pause",
        type=float,
        default=6
    )

    parser.add_argument(
        "--diagnose",
        action="store_true"
    )

    args = parser.parse_args()

    benchmark = BASE / "knowflow_test_benchmark.csv"

    with benchmark.open(

        encoding="utf-8-sig",

        newline=""

    ) as file:

        rows = list(
            csv.DictReader(file)
        )

    question_ids = [

        row["question_id"]

        for row in rows
    ]

    if (

        len(question_ids) != len(set(question_ids))

        or set(args.ids or []) - set(question_ids)

        or args.pause < 0
    ):

        parser.error(
            "Check benchmark IDs and pause."
        )

    # Run either selected questions or the full benchmark.

    rows = [

        row

        for row in rows

        if not args.ids

        or row["question_id"] in args.ids
    ]

    timestamp = datetime.now().strftime(
        "%Y%m%d_%H%M%S_%f"
    )

    output = BASE / f"main_audit_{timestamp}.csv"

    print("=" * 70)

    print("KNOWFLOW AI - MAIN PIPELINE AUDIT")

    print("=" * 70)

    print("Selected questions:", len(rows))

    print("Request pause:", args.pause, "seconds")

    print("Diagnostics:", args.diagnose)

    print("Output:", output)

    pipeline = AuditPipeline()

    counts = Counter()

    times = []

    try:

        with output.open(

            "x",

            encoding="utf-8-sig",

            newline=""

        ) as file:

            for index, row in enumerate(rows):

                # Pause between benchmark questions.
                # This pause is excluded from latency metrics.

                if index:

                    time.sleep(args.pause)

                print("\n" + "-" * 70)

                print(
                    "Question ID:",
                    row["question_id"]
                )

                print(
                    "Question:",
                    row["question"]
                )

                print("-" * 70)

                result = evaluate(

                    pipeline,

                    row,

                    args.diagnose
                )

                if index == 0:

                    writer = csv.DictWriter(

                        file,

                        fieldnames=list(result)
                    )

                    writer.writeheader()

                writer.writerow(result)

                file.flush()

                counts[result["status"]] += 1

                times.append(
                    result["total_seconds"]
                )

                print(
                    "Status:",
                    result["status"]
                )

                print(
                    "Expected:",
                    row["reference_answer"]
                )

                print(
                    "Generated:",
                    result["generated_answer"]
                )

                print(
                    "Retrieved IDs:",
                    result["retrieved_ids"]
                )

                print(
                    "Evidence complete:",
                    result["evidence_complete"]
                )

                print(
                    "Required evidence cited:",
                    result["cited_required_evidence"]
                )

                print(
                    "Provider attempts:",
                    result["provider_attempts"]
                )

                print(
                    "Retrieval time:",
                    result["retrieval_seconds"]
                )

                print(
                    "Generation time:",
                    result["generation_seconds"]
                )

                print(
                    "Total time:",
                    result["total_seconds"]
                )

                if result["error"]:

                    print(
                        "Error:",
                        result["error"]
                    )

                    print(
                        "Failed claim:",
                        result["failed_claim"]
                    )

                    print(
                        "Failed source:",
                        result["failed_source"]
                    )

                    print(
                        "Fallback available:",
                        result["fallback_available"]
                    )

                print(
                    "Progress:",
                    index + 1,
                    "/",
                    len(rows)
                )

                # Protect quota and stop on security failures.

                if result["status"] in {

                    "RATE_LIMITED",

                    "SECURITY_ERROR"
                }:

                    print(
                        "\nStopping early. "
                        "Remaining questions are untested."
                    )

                    break

    finally:

        pipeline.close()


    # =====================================================
    # SUMMARY
    # =====================================================

    print("\n" + "=" * 70)

    print("EVALUATION SUMMARY")

    print("=" * 70)

    print("Planned questions:", len(rows))

    print("Attempted questions:", len(times))

    print("Untested questions:", len(rows) - len(times))

    for status, count in counts.items():

        print(f"{status}: {count}")

    completed = (

        counts["ANSWERED"]

        + counts["ABSTAINED"]

        + counts["PARTIAL"]
    )

    if times:

        print(

            "Response completion rate:",

            f"{completed / len(times) * 100:.2f}%"
        )

        print(

            "Average latency:",

            round(statistics.mean(times), 3),

            "seconds"
        )

        print(

            "Median latency:",

            round(statistics.median(times), 3),

            "seconds"
        )

    if len(times) > 1:

        p95 = statistics.quantiles(

            times,

            n=100,

            method="inclusive"
        )[94]

        print(

            "P95 latency:",

            round(p95, 3),

            "seconds"
        )

    print("\nResults saved to:", output)

    print("=" * 70)


if __name__ == "__main__":

    main()