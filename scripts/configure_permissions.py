from contextlib import closing

from database.db_manager import DatabaseManager
from security.access_control import AccessController


RESTRICTED_CHUNKS = {
    "HR-101-v3.0-s2.2": "hr_officer",
    "FIN-102-v4.0-s3.1": "finance_officer",
    "FIN-102-v3.0-s2.2": "finance_officer"
}


def configure_permissions():

    db = DatabaseManager()

    with closing(db.connect()) as conn, conn:

        # Validate everything before modifying permissions

        for chunk_id, allowed_role in RESTRICTED_CHUNKS.items():

            chunk = conn.execute(
                """
                SELECT chunk_id, section_title
                FROM policy_chunks
                WHERE chunk_id = ?
                """,
                (chunk_id,)
            ).fetchone()

            if chunk is None:
                raise ValueError(f"Chunk not found: {chunk_id}")

            permission = conn.execute(
                """
                SELECT role
                FROM chunk_permissions
                WHERE chunk_id = ?
                AND role = ?
                """,
                (chunk_id, allowed_role)
            ).fetchone()

            if permission is None:
                raise ValueError(
                    f"Required permission missing: {chunk_id}"
                )

        # Remove permissions for unauthorized roles

        for chunk_id, allowed_role in RESTRICTED_CHUNKS.items():

            conn.execute(
                """
                DELETE FROM chunk_permissions
                WHERE chunk_id = ?
                AND role != ?
                """,
                (chunk_id, allowed_role)
            )

            print(
                f"{chunk_id} restricted to {allowed_role}"
            )


def main():

    print("=" * 60)
    print("KNOWFLOW AI - PERMISSION CONFIGURATION")
    print("=" * 60)

    configure_permissions()

    controller = AccessController()

    print("\nPermission Summary")
    print("-" * 60)

    for role in [
        "employee",
        "hr_officer",
        "finance_officer"
    ]:

        allowed = controller.get_allowed_chunk_ids(role)

        print(f"{role}: {len(allowed)} permitted chunks")

    print("\nPermission configuration completed.")


if __name__ == "__main__":

    main()