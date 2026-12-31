import json
from pathlib import Path

import numpy as np
from sentence_transformers import SentenceTransformer

BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_PATH = BASE_DIR / "data" / "processed" / "chunks.json"
OUTPUT_PATH = BASE_DIR / "data" / "processed" / "embeddings.json"

MODEL_NAME = "BAAI/bge-small-en-v1.5"
MODEL_CACHE = BASE_DIR / "storage" / "models"

QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


class EmbeddingModel:

    def __init__(self):

        self.model = SentenceTransformer(
            MODEL_NAME,
            device="cpu",
            cache_folder=str(MODEL_CACHE)
        )

    def embed_documents(self, texts):

        return self.model.encode(
            texts,
            batch_size=16,
            normalize_embeddings=True,
            show_progress_bar=True
        )

    def embed_query(self, query):

        return self.model.encode(
            QUERY_PREFIX + query,
            normalize_embeddings=True
        )


def generate_embeddings():

    with open(INPUT_PATH, encoding="utf-8") as file:
        chunks = json.load(file)

    if not chunks:
        raise ValueError("No chunks available for embedding.")

    print("=" * 60)
    print("KNOWFLOW AI - EMBEDDING GENERATION")
    print("=" * 60)

    print("Embedding model:", MODEL_NAME)
    print("Total chunks:", len(chunks))

    embedding_model = EmbeddingModel()

    texts = [
        f"Policy: {chunk['policy_id']}\n"
        f"Category: {chunk['category']}\n"
        f"{chunk['text']}"
        for chunk in chunks
    ]

    # Check token lengths to avoid silent truncation
    token_lengths = [
        len(
            embedding_model.model.tokenizer(
                text,
                truncation=False
            )["input_ids"]
        )
        for text in texts
    ]

    max_tokens = embedding_model.model.max_seq_length

    if max(token_lengths) > max_tokens:
        raise ValueError(
            f"Chunk exceeds model token limit of {max_tokens}"
        )

    embeddings = embedding_model.embed_documents(texts)

    records = []

    for chunk, vector in zip(chunks, embeddings):

        records.append({
            **chunk,
            "embedding": vector.tolist()
        })

    output = {
        "model_name": MODEL_NAME,
        "embedding_dimension": embeddings.shape[1],
        "records": records
    }

    with open(OUTPUT_PATH, "w", encoding="utf-8") as file:

        json.dump(
            output,
            file,
            indent=4,
            ensure_ascii=False
        )

    print("\nEmbedding statistics:")
    print("Embedding shape:", embeddings.shape)
    print("Embedding dimension:", embeddings.shape[1])
    print("Maximum chunk tokens:", max(token_lengths))
    print("Sample vector:", embeddings[0][:5])
    print("Sample vector norm:", np.linalg.norm(embeddings[0]))

    print("\nOutput saved to:", OUTPUT_PATH)


if __name__ == "__main__":

    generate_embeddings()