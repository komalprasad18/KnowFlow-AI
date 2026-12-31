import time
import logging

import uvicorn

from api.main import app, get_pipeline


logging.basicConfig(

    level=logging.INFO,

    format=(
        "%(asctime)s | "
        "%(levelname)s | "
        "%(message)s"
    )
)


logger = logging.getLogger("knowflow")


def warmup_pipeline(pipeline):

    print("\n" + "=" * 65)

    print("KNOWFLOW AI - MODEL INITIALIZATION")

    print("=" * 65)

    start = time.perf_counter()

    print("\n[1/3] Initializing hybrid retrieval...")

    retrieval_start = time.perf_counter()

    # Initialize embedding model, BM25 and Qdrant.

    _ = pipeline.hybrid_retriever

    retrieval_time = (
        time.perf_counter() - retrieval_start
    )

    print(
        f"Hybrid retriever initialized in "
        f"{retrieval_time:.3f} seconds"
    )

    print("\n[2/3] Loading reranker and warming up retrieval...")

    warmup_start = time.perf_counter()

    # Retrieval only. No Gemini request.

    result = pipeline.retrieve_details(

        question="When does contractor system access expire?",

        configuration="C",

        user_role="employee",

        top_k=5
    )

    warmup_time = (
        time.perf_counter() - warmup_start
    )

    if not result["chunks"]:

        raise RuntimeError(
            "Warm-up failed. No authorized chunks retrieved."
        )

    analysis = result.get("analysis") or {}

    if analysis.get("extractive"):

        raise RuntimeError(
            "Warm-up did not execute hybrid retrieval."
        )

    if pipeline.reranker is None:

        raise RuntimeError(
            "Reranker initialization failed."
        )

    print(
        f"Reranker and retrieval warm-up completed "
        f"in {warmup_time:.3f} seconds"
    )

    print(
        "Retrieved chunks:",
        len(result["chunks"])
    )

    print("\n[3/3] Checking warm retrieval performance...")

    verification_start = time.perf_counter()

    verification = pipeline.retrieve_details(

        question="What are the current core collaboration hours?",

        configuration="C",

        user_role="employee",

        top_k=5
    )

    verification_time = (
        time.perf_counter() - verification_start
    )

    if not verification["chunks"]:

        raise RuntimeError(
            "Retrieval verification failed."
        )

    print(
        f"Warm retrieval time: "
        f"{verification_time:.3f} seconds"
    )

    total_time = time.perf_counter() - start

    print("\n" + "=" * 65)

    print("INITIALIZATION SUMMARY")

    print("=" * 65)

    print("Embedding model: READY")

    print("BM25 retriever: READY")

    print("Vector database: READY")

    print("Cross-encoder reranker: READY")

    print("Gemini: Loaded on first generation request")

    print(
        f"Total initialization time: "
        f"{total_time:.3f} seconds"
    )

    print("=" * 65)

    print("KNOWFLOW AI IS READY")

    print("=" * 65 + "\n")


def main():

    pipeline = get_pipeline()

    try:

        warmup_pipeline(pipeline)

        uvicorn.run(

            app,

            host="127.0.0.1",

            port=8000,

            workers=1,

            reload=False,

            log_level="info"
        )

    except KeyboardInterrupt:

        print("\nStopping KnowFlow AI...")

    except Exception as exc:

        logger.error(
            "Startup failed: %s",
            type(exc).__name__
        )

        raise

    finally:

        if get_pipeline.cache_info().currsize:

            pipeline.close()

            get_pipeline.cache_clear()


if __name__ == "__main__":

    main()