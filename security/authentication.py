import argparse
import re
import secrets
import sqlite3

from contextlib import closing
from getpass import getpass

from argon2 import PasswordHasher
from argon2.exceptions import (
    VerificationError,
    InvalidHashError
)

from database.db_manager import DatabaseManager


class AuthenticationService:

    def __init__(self):

        self.db = DatabaseManager()
        self.hasher = PasswordHasher()

        self.dummy_hash = self.hasher.hash(
            secrets.token_urlsafe(32)
        )

    def create_user(self, username, password, role):

        username = username.strip().lower()
        role = role.strip().lower()

        if not re.fullmatch(r"[a-z0-9_]{3,40}", username):
            raise ValueError("Invalid username format.")

        if len(password) < 15 or len(password) > 128:
            raise ValueError(
                "Password must contain 15 to 128 characters."
            )

        with closing(self.db.connect()) as conn:

            valid_role = conn.execute(
                "SELECT role FROM roles WHERE role = ?",
                (role,)
            ).fetchone()

            if valid_role is None:
                raise ValueError("Invalid role.")

            password_hash = self.hasher.hash(password)

            try:
                with conn:

                    cursor = conn.execute(
                        """
                        INSERT INTO users (
                            username,
                            password_hash,
                            role
                        )
                        VALUES (?, ?, ?)
                        """,
                        (username, password_hash, role)
                    )

                    return cursor.lastrowid

            except sqlite3.IntegrityError as error:
                raise ValueError(
                    "Unable to create user. Username may already exist."
                ) from error

    def authenticate(self, username, password):

        username = username.strip().lower()

        if not password or len(password) > 128:
            return None

        with closing(self.db.connect()) as conn:

            user = conn.execute(
                """
                SELECT
                    user_id,
                    username,
                    password_hash,
                    role,
                    is_active
                FROM users
                WHERE username = ?
                """,
                (username,)
            ).fetchone()

            password_hash = (
                user["password_hash"]
                if user is not None
                else self.dummy_hash
            )

            try:

                self.hasher.verify(
                    password_hash,
                    password
                )

            except (VerificationError, InvalidHashError):

                return None

            if user is None or not user["is_active"]:
                return None

            if self.hasher.check_needs_rehash(password_hash):

                new_hash = self.hasher.hash(password)

                with conn:

                    conn.execute(
                        """
                        UPDATE users
                        SET password_hash = ?
                        WHERE user_id = ?
                        AND password_hash = ?
                        """,
                        (
                            new_hash,
                            user["user_id"],
                            password_hash
                        )
                    )

            return {
                "user_id": user["user_id"],
                "username": user["username"],
                "role": user["role"]
            }


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "action",
        choices=["create", "login"]
    )

    args = parser.parse_args()

    auth = AuthenticationService()

    print("=" * 60)
    print("KNOWFLOW AI - AUTHENTICATION")
    print("=" * 60)

    if args.action == "create":

        username = input("Username: ").strip()
        role = input("Role: ").strip()

        password = getpass("Password: ")
        confirm_password = getpass("Confirm password: ")

        if password != confirm_password:

            print("Passwords do not match.")
            return

        try:

            user_id = auth.create_user(
                username,
                password,
                role
            )

            print("\nUser created successfully.")
            print(f"User ID: {user_id}")
            print(f"Username: {username.lower()}")
            print(f"Role: {role.lower()}")

        except ValueError as error:

            print(f"Error: {error}")

    elif args.action == "login":

        username = input("Username: ").strip()
        password = getpass("Password: ")

        user = auth.authenticate(username, password)

        if user is None:

            print("\nAuthentication failed.")
            print("Invalid credentials or inactive account.")

        else:

            print("\nAuthentication successful.")
            print(f"User ID: {user['user_id']}")
            print(f"Username: {user['username']}")
            print(f"Role: {user['role']}")


if __name__ == "__main__":

    main()