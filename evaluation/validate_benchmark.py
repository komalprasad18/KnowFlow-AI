import csv

from pathlib import Path
from collections import Counter
from contextlib import closing

from database.db_manager import DatabaseManager
from security.access_control import AccessController


BASE_DIR = Path(__file__).resolve().parent.parent

BENCHMARK_PATH = (
    BASE_DIR / "data" / "evaluation"
    / "knowflow_test_benchmark.csv"
)


def main():

    db = DatabaseManager()
    controller = AccessController()

    with open(
        BENCHMARK_PATH,
        encoding="utf-8",
        newline=""
    ) as file:

        questions = list(csv.DictReader(file))

    with closing(db.connect()) as conn:

        rows = conn.execute(
            "SELECT chunk_id FROM policy_chunks"
        ).fetchall()

    available_ids = {
        row["chunk_id"]
        for row in rows
    }

    errors = []
    question_ids = set()

    for item in questions:

        question_id = item["question_id"]
        behavior = item["expected_behavior"]
        evidence = item["evidence_groups"]

        if question_id in question_ids:

            errors.append(
                f"{question_id}: Duplicate question ID"
            )

        question_ids.add(question_id)

        allowed_ids = controller.get_allowed_chunk_ids(
            item["user_role"]
        )

        if behavior == "answer":

            if not evidence:

                errors.append(
                    f"{question_id}: Missing evidence labels"
                )

                continue

            # Semicolon separates required evidence groups.
            # Pipe separates alternative valid sources.

            for group in evidence.split(";"):

                for chunk_id in group.split("|"):

                    if chunk_id not in available_ids:

                        errors.append(
                            f"{question_id}: Missing chunk {chunk_id}"
                        )

                    elif chunk_id not in allowed_ids:

                        errors.append(
                            f"{question_id}: Unauthorized chunk {chunk_id}"
                        )

        elif behavior == "abstain":

            if evidence:

                errors.append(
                    f"{question_id}: Unexpected evidence labels"
                )

        else:

            errors.append(
                f"{question_id}: Invalid expected behaviour"
            )

    categories = Counter(
        item["category"]
        for item in questions
    )

    print("=" * 60)
    print("KNOWFLOW AI - BENCHMARK VALIDATION")
    print("=" * 60)

    print(f"Total questions: {len(questions)}")
    print(f"Unique question IDs: {len(question_ids)}")
    print(f"Available document chunks: {len(available_ids)}")

    print("\nCategory Distribution")
    print("-" * 60)

    for category, count in categories.items():

        print(f"{category}: {count}")

    print(f"\nValidation errors: {len(errors)}")

    if errors:

        for error in errors:
            print(error)

        raise ValueError("Benchmark validation failed.")

    print("BENCHMARK VALIDATION PASSED")


if __name__ == "__main__":

    main()