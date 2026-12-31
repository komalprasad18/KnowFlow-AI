import json
import logging

from intelligence.rag_pipeline import RAGPipeline

import intelligence.answer_generator as generator


logging.basicConfig(
    level=logging.INFO
)


# =========================================================
# CAPTURE ORIGINAL GEMINI FUNCTION
# =========================================================

original_request = generator.request_gemini


# =========================================================
# INSPECT GEMINI INPUT AND OUTPUT
# =========================================================

def debug_request(
    call,
    chunks,
    role,
    **kwargs
):

    payload = json.loads(
        kwargs["contents"]
    )

    print("\n" + "=" * 70)
    print("GEMINI INPUT DIAGNOSTICS")
    print("=" * 70)

    print(
        "Question:",
        payload.get("question")
    )

    print(
        "Comparison mode:",
        payload.get("extract_only")
    )

    print(
        "Resolution status:",
        payload.get("resolution_status")
    )

    print("\nQuery analysis:")

    print(
        json.dumps(
            payload.get("query_analysis"),
            indent=4
        )
    )

    documents = payload.get(
        "policy_evidence",
        []
    )

    print(
        "\nTotal sources:",
        len(documents)
    )

    for document in documents:

        print("\n" + "-" * 70)

        print(
            "Source:",
            document.get("source_id")
        )

        print(
            "Chunk ID:",
            document.get("chunk_id")
        )

        print(
            "Policy:",
            document.get("policy_id")
        )

        print(
            "Version:",
            document.get("version")
        )

        print(
            "Valid from:",
            document.get("valid_from")
        )

        print(
            "Valid to:",
            document.get("valid_to")
        )

        print(
            "Section:",
            document.get("section_title")
        )

        passages = document.get(
            "passages",
            {}
        )

        print("\nEvidence passages:")

        for passage_id, text in passages.items():

            print(
                f"\n[{passage_id}]"
            )

            print(text)

    print("\n" + "=" * 70)
    print("CALLING GEMINI")
    print("=" * 70)

    response = original_request(
        call,
        chunks,
        role,
        **kwargs
    )

    print("\n" + "=" * 70)
    print("RAW GEMINI RESPONSE")
    print("=" * 70)

    try:

        result = json.loads(
            response.text
        )

        print(
            json.dumps(
                result,
                indent=4,
                ensure_ascii=False
            )
        )

    except (ValueError, TypeError):

        print(response.text)

    return response


# =========================================================
# RUN PIPELINE
# =========================================================

def main():

    generator.request_gemini = debug_request

    pipeline = RAGPipeline()

    try:

        while True:

            question = input(
                "\nEnter question: "
            ).strip()

            if question.lower() in {
                "exit",
                "quit"
            }:

                break

            if not question:

                continue

            try:

                result = pipeline.ask(

                    question=question,

                    configuration="C",

                    user_role="employee",

                    top_k=5
                )

                print("\n" + "=" * 70)
                print("FINAL PIPELINE RESULT")
                print("=" * 70)

                print(
                    "Answer:",
                    result.get("answer")
                )

                print(
                    "Answer method:",
                    result.get("answer_method")
                )

                print(
                    "Resolution:",
                    result.get("resolution_status")
                )

                print(
                    "Retrieved chunks:",
                    [
                        chunk.get("chunk_id")
                        for chunk in result.get(
                            "sources",
                            []
                        )
                    ]
                )

                print(
                    "Retrieval time:",
                    result.get("retrieval_time")
                )

                print(
                    "Generation time:",
                    result.get("generation_time")
                )

            except Exception as error:

                print(
                    "Error type:",
                    type(error).__name__
                )

                print(
                    "Error:",
                    str(error)
                )

    finally:

        pipeline.close()

        generator.request_gemini = (
            original_request
        )


if __name__ == "__main__":

    main()