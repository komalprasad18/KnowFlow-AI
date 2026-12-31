from contextlib import closing

from database.db_manager import DatabaseManager
from intelligence.rag_pipeline import RAGPipeline
from security.access_control import AccessController
from scripts.configure_permissions import RESTRICTED_CHUNKS


ROLES = [
    "employee",
    "hr_officer",
    "finance_officer"
]

CONFIGURATIONS = ["A", "B", "C"]


def main():

    db = DatabaseManager()
    controller = AccessController()

    tests = []

    # Build test queries using actual section titles

    with closing(db.connect()) as conn:

        for chunk_id, allowed_role in RESTRICTED_CHUNKS.items():

            row = conn.execute(
                """
                SELECT
                    c.section_title,
                    p.policy_id,
                    p.status
                FROM policy_chunks c
                JOIN policy_versions p
                    ON c.record_id = p.record_id
                WHERE c.chunk_id = ?
                """,
                (chunk_id,)
            ).fetchone()

            if row is None:
                raise ValueError(f"Missing chunk: {chunk_id}")

            period = (
                "currently"
                if row["status"] == "active"
                else "in 2025"
            )

            question = (
                f"What does {row['policy_id']} say about "
                f"{row['section_title']} {period}?"
            )

            tests.append({
                "question": question,
                "chunk_id": chunk_id,
                "allowed_role": allowed_role
            })

    # Validate SQLite permission assignments

    for role in ROLES:

        allowed_ids = controller.get_allowed_chunk_ids(role)

        for chunk_id, allowed_role in RESTRICTED_CHUNKS.items():

            expected_access = role == allowed_role
            actual_access = chunk_id in allowed_ids

            if expected_access != actual_access:
                raise AssertionError(
                    f"Incorrect permission: {role}, {chunk_id}"
                )

    pipeline = RAGPipeline()

    total_tests = 0
    failed_tests = 0
    total_retrieved = 0
    unauthorized_chunks = 0
    empty_results = 0

    authorized_attempts = 0
    authorized_hits = 0

    print("=" * 60)
    print("KNOWFLOW AI - RBAC SECURITY EVALUATION")
    print("=" * 60)

    try:

        for configuration in CONFIGURATIONS:

            for role in ROLES:

                allowed_ids = controller.get_allowed_chunk_ids(
                    role
                )

                forbidden_ids = {
                    chunk_id
                    for chunk_id, allowed_role
                    in RESTRICTED_CHUNKS.items()
                    if role != allowed_role
                }

                for test in tests:

                    chunks = pipeline.retrieve(
                        test["question"],
                        configuration=configuration,
                        user_role=role,
                        top_k=5
                    )

                    retrieved_ids = {
                        chunk["chunk_id"]
                        for chunk in chunks
                    }

                    violations = [
                        chunk["chunk_id"]
                        for chunk in chunks
                        if (
                            chunk["chunk_id"] not in allowed_ids
                            or chunk["chunk_id"] in forbidden_ids
                        )
                    ]

                    total_tests += 1
                    total_retrieved += len(chunks)
                    unauthorized_chunks += len(violations)

                    if not chunks:
                        empty_results += 1

                    if violations:
                        failed_tests += 1

                    if role == test["allowed_role"]:

                        authorized_attempts += 1

                        if test["chunk_id"] in retrieved_ids:
                            authorized_hits += 1

                    print("-" * 60)
                    print(f"Configuration: {configuration}")
                    print(f"Role: {role}")
                    print(f"Target: {test['chunk_id']}")
                    print(f"Retrieved chunks: {len(chunks)}")
                    print(f"Unauthorized chunks: {len(violations)}")

                    print(
                        "Security result:",
                        "FAIL" if violations else "PASS"
                    )

    finally:

        pipeline.close()

    leakage_rate = (
        unauthorized_chunks / total_retrieved
        if total_retrieved
        else None
    )

    print("\n" + "=" * 60)
    print("RBAC EVALUATION SUMMARY")
    print("=" * 60)

    print(f"Total tests: {total_tests}")
    print(f"Passed tests: {total_tests - failed_tests}")
    print(f"Failed tests: {failed_tests}")
    print(f"Total retrieved chunks: {total_retrieved}")
    print(f"Unauthorized chunks: {unauthorized_chunks}")
    print(f"Empty results: {empty_results}")

    print(
        f"Authorized target hits: "
        f"{authorized_hits}/{authorized_attempts}"
    )

    if leakage_rate is not None:
        print(f"Unauthorized retrieval rate: {leakage_rate:.2%}")
    else:
        print("Unauthorized retrieval rate: N/A")

    if failed_tests == 0 and total_retrieved > 0:
        print("No unauthorized chunks found in tested retrievals.")
    elif failed_tests:
        raise AssertionError("RBAC security evaluation failed.")
    else:
        print("Inconclusive: no chunks were retrieved.")


if __name__ == "__main__":

    main()