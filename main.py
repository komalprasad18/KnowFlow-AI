from getpass import getpass

from intelligence.rag_pipeline import RAGPipeline
from security.authentication import AuthenticationService
from security.access_control import AccessController


def main():

    print("=" * 60)
    print("KNOWFLOW AI - SECURE ENTERPRISE ASSISTANT")
    print("=" * 60)

    auth = AuthenticationService()
    access_controller = AccessController()

    # User authentication

    username = input("Username: ").strip()
    password = getpass("Password: ")

    user = auth.authenticate(username, password)

    del password

    if user is None:

        print("Authentication failed.")
        return

    user_id = user["user_id"]

    print("\nAuthentication successful.")
    print(f"Welcome, {user['username']}")
    print(f"Role: {user['role']}")

    print("\nLoading KnowFlow AI...")

    pipeline = RAGPipeline()

    configuration = "C"

    print("\nConfiguration: C")
    print("Enter 'exit' to quit.")
    print("Use 'mode a', 'mode b', or 'mode c' to switch.")

    try:

        while True:

            question = input("\nEnter your question: ").strip()

            if question.lower() == "exit":

                print("Session closed.")
                break

            if question.lower() in ["mode a", "mode b", "mode c"]:

                configuration = question[-1].upper()

                print(f"Configuration changed to {configuration}")
                continue

            if not question:
                continue

            # Retrieve current user role from SQLite

            current_user = access_controller.get_active_user(
                user_id
            )

            if current_user is None:

                print("Account is inactive. Session terminated.")
                break

            user_role = current_user["role"]

            result = pipeline.ask(
                question,
                configuration=configuration,
                user_role=user_role,
                top_k=5
            )

            # Recheck account and role before displaying results

            verified_user = access_controller.get_active_user(
                user_id
            )

            if (
                verified_user is None
                or verified_user["role"] != user_role
            ):

                print("Account permissions changed. Please log in again.")
                break

            if not access_controller.verify_chunks(
                result["sources"],
                user_role
            ):

                print("Unable to return authorized evidence.")
                continue

            print("\n" + "=" * 60)
            print("ANSWER")
            print("=" * 60)

            print(result["answer"])

            print("\nSources")
            print("-" * 60)

            for index, source in enumerate(
                result["sources"], start=1
            ):

                print(
                    f"[S{index}] "
                    f"{source['chunk_id']} | "
                    f"{source['section_title']}"
                )

            print("\nPerformance")
            print("-" * 60)

            print(
                f"Retrieval: {result['retrieval_time']:.2f} ms"
            )

            print(
                f"Generation: {result['generation_time']:.2f} ms"
            )

            print(
                f"Total: {result['total_time']:.2f} ms"
            )

    finally:

        pipeline.close()


if __name__ == "__main__":

    main()