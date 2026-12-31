import json
import re
from pathlib import Path

from rank_bm25 import BM25Okapi

BASE_DIR = Path(__file__).resolve().parent.parent

CHUNKS_PATH = BASE_DIR / "data" / "processed" / "chunks.json"

VALID_ROLES = {
    "employee",
    "hr_officer",
    "finance_officer"
}


def tokenize(text):

    text = text.lower()

    # Normalize numerical formatting
    text = re.sub(r"(?<=\d),(?=\d)", "", text)

    return re.findall(
        r"[a-z]+-\d+|\d+(?:\.\d+)?|[a-z]+",
        text
    )


class SparseRetriever:

    def __init__(self):

        with open(CHUNKS_PATH, encoding="utf-8") as file:

            self.chunks = json.load(file)

    def search(
        self,
        query,
        user_role="employee",
        top_k=5,
        allowed_chunk_ids=None
    ):

        if user_role not in VALID_ROLES:
            raise PermissionError("Invalid user role")

        allowed_ids = (
            set(allowed_chunk_ids)
            if allowed_chunk_ids is not None
            else None
        )

        # Permission and temporal filtering
        allowed_chunks = [
            chunk for chunk in self.chunks
            if user_role in chunk["allowed_roles"]
            and (
                allowed_ids is None
                or chunk["chunk_id"] in allowed_ids
            )
        ]

        if not allowed_chunks:
            return []

        corpus = [
            tokenize(
                f"{chunk['policy_id']} "
                f"{chunk['category']} "
                f"{chunk['text']}"
            )
            for chunk in allowed_chunks
        ]

        query_tokens = tokenize(query)

        if not query_tokens:
            return []

        # Initialize BM25
        bm25 = BM25Okapi(corpus)

        scores = bm25.get_scores(query_tokens)

        query_terms = set(query_tokens)

        results = []

        for i, score in enumerate(scores):

            if not query_terms.intersection(corpus[i]):
                continue

            results.append({
                **allowed_chunks[i],
                "score": float(score)
            })

        results.sort(
            key=lambda item: (
                -item["score"],
                item["chunk_id"]
            )
        )

        return results[:top_k]


if __name__ == "__main__":

    retriever = SparseRetriever()

    print("=" * 60)
    print("KNOWFLOW AI - BM25 SPARSE RETRIEVAL")
    print("=" * 60)

    while True:

        query = input("\nEnter your question: ").strip()

        if query.lower() == "exit":
            break

        if not query:
            continue

        results = retriever.search(
            query=query,
            user_role="employee",
            top_k=5
        )

        print("\nRetrieved chunks:", len(results))

        for rank, result in enumerate(results, start=1):

            print("\n" + "-" * 60)
            print("Rank:", rank)
            print("Chunk ID:", result["chunk_id"])
            print("Section:", result["section_title"])
            print("Version:", result["version"])
            print("BM25 Score:", round(result["score"], 4))

            print("\nText Preview:")
            print(result["text"][:300])