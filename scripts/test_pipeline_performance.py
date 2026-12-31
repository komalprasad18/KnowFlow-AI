import time
import statistics

from intelligence.rag_pipeline import RAGPipeline


QUESTIONS = [

    "Hi",

    "What is the current annual earned leave entitlement?",

    "Compare the expense claim deadlines in 2025 and 2026.",

    "What is the current minimum password length?",

    "When does contractor system access expire?",

    "When does contractor system access expire?",

    "What are the approval requirements for domestic business travel?",

    "What are the current core collaboration hours?",

    "Who is the CEO of Google?"
]


def run_diagnostics():

    print("=" * 70)
    print("KNOWFLOW AI - PIPELINE PERFORMANCE DIAGNOSTICS")
    print("=" * 70)

    start = time.perf_counter()

    pipeline = RAGPipeline()

    initialization_time = time.perf_counter() - start

    print(
        "Pipeline initialization:",
        round(initialization_time, 3),
        "seconds"
    )

    results = []

    failures = []

    original_retrieve = pipeline.retrieve_details

    timing = {}

    def timed_retrieve(*args, **kwargs):

        retrieval_start = time.perf_counter()

        try:

            result = original_retrieve(*args, **kwargs)

            timing["chunks"] = len(result["chunks"])

            timing["context_chars"] = sum(
                len(chunk.get("text", ""))
                for chunk in result["chunks"]
            )

            return result

        finally:

            timing["retrieval"] = (
                time.perf_counter() - retrieval_start
            )

    pipeline.retrieve_details = timed_retrieve

    try:

        for index, question in enumerate(
            QUESTIONS,
            start=1
        ):

            print("\n" + "-" * 70)

            print(f"TEST {index}")

            print("Question:", question)

            print("-" * 70)

            timing.clear()

            start = time.perf_counter()

            try:

                response = pipeline.ask(

                    question=question,

                    configuration="C",

                    user_role="employee",

                    top_k=5
                )

                elapsed = time.perf_counter() - start

                retrieval_time = (
                    response["retrieval_time"] / 1000
                )

                generation_time = (
                    response["generation_time"] / 1000
                )

                method = response.get(
                    "answer_method",
                    "unknown"
                )

                print("Status: SUCCESS")

                print("Answer:", response["answer"])

                print("Answer method:", method)

                print(
                    "Resolution status:",
                    response["resolution_status"]
                )

                print(
                    "Retrieved chunks:",
                    len(response["sources"])
                )

                print(
                    "Context characters:",
                    timing.get("context_chars", 0)
                )

                print(
                    "Retrieval time:",
                    round(retrieval_time, 3),
                    "seconds"
                )

                print(
                    "Generation time:",
                    round(generation_time, 3),
                    "seconds"
                )

                print(
                    "Total time:",
                    round(elapsed, 3),
                    "seconds"
                )

                results.append({

                    "question": question,

                    "method": method,

                    "retrieval": retrieval_time,

                    "generation": generation_time,

                    "total": elapsed
                })

            except Exception as exc:

                elapsed = time.perf_counter() - start

                retrieval_time = timing.get(
                    "retrieval",
                    0
                )

                print("Status: FAILED")

                print("Error type:", type(exc).__name__)

                print(
                    "Status code:",
                    getattr(exc, "status_code", "unknown")
                )

                print(
                    "Retrieval time:",
                    round(retrieval_time, 3),
                    "seconds"
                )

                print(
                    "Total elapsed time:",
                    round(elapsed, 3),
                    "seconds"
                )

                failures.append({

                    "question": question,

                    "error": type(exc).__name__,

                    "elapsed": elapsed
                })

                if getattr(exc, "status_code", None) == 429:

                    print("Rate limit reached. Stopping tests.")

                    break

    finally:

        pipeline.close()

    print("\n" + "=" * 70)

    print("PERFORMANCE SUMMARY")

    print("=" * 70)

    print("Total planned tests:", len(QUESTIONS))

    print("Successful:", len(results))

    print("Failed:", len(failures))

    if not results:
        return

    for method in ["direct", "extractive", "generated"]:

        group = [

            row for row in results

            if row["method"] == method
        ]

        if not group:
            continue

        print("\n" + "-" * 50)

        print("Method:", method.upper())

        print("Questions:", len(group))

        for metric in [
            "retrieval",
            "generation",
            "total"
        ]:

            values = [
                row[metric]
                for row in group
            ]

            print(
                f"Average {metric}:",
                round(statistics.mean(values), 3),
                "seconds"
            )

        print(
            "Maximum latency:",
            round(max(row["total"] for row in group), 3),
            "seconds"
        )

    print("\n" + "=" * 70)

    print("DIAGNOSTICS COMPLETED")

    print("=" * 70)


if __name__ == "__main__":

    run_diagnostics()