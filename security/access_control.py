from contextlib import closing

from database.db_manager import DatabaseManager


class AccessController:

    def __init__(self):

        self.db = DatabaseManager()

    def get_allowed_chunk_ids(self, user_role):

        with closing(self.db.connect()) as conn:

            rows = conn.execute(
                """
                SELECT chunk_id
                FROM chunk_permissions
                WHERE role = ?
                """,
                (user_role,)
            ).fetchall()

        return {
            row["chunk_id"]
            for row in rows
        }

    def filter_chunks(self, chunks, user_role):

        allowed_ids = self.get_allowed_chunk_ids(
            user_role
        )

        return [
            chunk for chunk in chunks
            if chunk["chunk_id"] in allowed_ids
        ]

    def verify_chunks(self, chunks, user_role):

        allowed_ids = self.get_allowed_chunk_ids(
            user_role
        )

        return all(
            chunk["chunk_id"] in allowed_ids
            for chunk in chunks
        )

    def get_active_user(self, user_id):

        with closing(self.db.connect()) as conn:

            user = conn.execute(
                """
                SELECT user_id, username, role
                FROM users
                WHERE user_id = ?
                AND is_active = 1
                """,
                (user_id,)
            ).fetchone()

        return dict(user) if user else None


if __name__ == "__main__":

    controller = AccessController()

    print("=" * 60)
    print("KNOWFLOW AI - ACCESS CONTROL")
    print("=" * 60)

    roles = [
        "employee",
        "hr_officer",
        "finance_officer",
        "unknown_role"
    ]

    for role in roles:

        allowed_ids = controller.get_allowed_chunk_ids(
            role
        )

        print(f"{role}: {len(allowed_ids)} permitted chunks")