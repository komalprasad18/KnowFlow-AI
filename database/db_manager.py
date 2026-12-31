import sqlite3
import json

from pathlib import Path
from contextlib import closing

BASE_DIR = Path(__file__).resolve().parent.parent

DB_PATH = BASE_DIR / "storage" / "knowflow.db"

SCHEMA_PATH = BASE_DIR / "database" / "schema.sql"

CHUNKS_PATH = BASE_DIR / "data" / "processed" / "chunks.json"


class DatabaseManager:

    def __init__(self):

        DB_PATH.parent.mkdir(
            parents=True,
            exist_ok=True
        )

    def connect(self):

        connection = sqlite3.connect(DB_PATH)

        connection.row_factory = sqlite3.Row

        connection.execute(
            "PRAGMA foreign_keys = ON"
        )

        return connection

    def initialize_database(self):

        schema = SCHEMA_PATH.read_text(
            encoding="utf-8"
        )

        with closing(self.connect()) as connection:

            connection.executescript(schema)

            connection.commit()

        print("Database initialized successfully.")

    def import_knowledge_base(self):

        with open(CHUNKS_PATH, encoding="utf-8") as file:

            chunks = json.load(file)

        with closing(self.connect()) as connection, connection:

            for chunk in chunks:

                # Import policy version metadata
                connection.execute(
                    """
                    INSERT INTO policy_versions (
                        record_id,
                        policy_id,
                        version,
                        category,
                        source_file,
                        source_document_id,
                        valid_from,
                        valid_to,
                        status,
                        source_type
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(record_id) DO NOTHING
                    """,
                    (
                        chunk["record_id"],
                        chunk["policy_id"],
                        chunk["version"],
                        chunk["category"],
                        chunk["source_file"],
                        chunk["source_document_id"],
                        chunk["valid_from"],
                        chunk["valid_to"],
                        chunk["status"],
                        chunk["source_type"]
                    )
                )

                # Import individual chunks
                cursor = connection.execute(
                    """
                    INSERT INTO policy_chunks (
                        chunk_id,
                        record_id,
                        page_number,
                        section_number,
                        section_title,
                        chunk_type,
                        text,
                        page_context
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(chunk_id) DO NOTHING
                    """,
                    (
                        chunk["chunk_id"],
                        chunk["record_id"],
                        chunk["page_number"],
                        chunk["section_number"],
                        chunk["section_title"],
                        chunk["chunk_type"],
                        chunk["text"],
                        chunk.get("page_context", "")
                    )
                )

                # Initialize permissions only for new chunks
                if cursor.rowcount == 1:

                    for role in chunk["allowed_roles"]:

                        connection.execute(
                            """
                            INSERT INTO chunk_permissions (
                                chunk_id,
                                role
                            )
                            VALUES (?, ?)
                            """,
                            (
                                chunk["chunk_id"],
                                role
                            )
                        )

        print("Knowledge base imported successfully.")

    def get_summary(self):

        tables = [
            "roles",
            "users",
            "policy_versions",
            "policy_chunks",
            "chunk_permissions"
        ]

        with closing(self.connect()) as connection:

            for table in tables:

                count = connection.execute(
                    f"SELECT COUNT(*) FROM {table}"
                ).fetchone()[0]

                print(f"{table}: {count}")

    def validate_database(self):

        with closing(self.connect()) as connection:

            integrity = connection.execute(
                "PRAGMA integrity_check"
            ).fetchone()[0]

            foreign_key_errors = connection.execute(
                "PRAGMA foreign_key_check"
            ).fetchall()

        print("\nIntegrity check:", integrity)

        print(
            "Foreign key errors:",
            len(foreign_key_errors)
        )


if __name__ == "__main__":

    db = DatabaseManager()

    print("=" * 60)
    print("KNOWFLOW AI - SQLITE DATABASE INITIALIZATION")
    print("=" * 60)

    db.initialize_database()

    db.import_knowledge_base()

    print("\nDATABASE SUMMARY")
    print("-" * 60)

    db.get_summary()

    db.validate_database()

    print("\nDatabase path:", DB_PATH)